"""Route care requests and display source-backed information."""

import re
from typing import Literal

from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from ..utils.groq_ranking import rank_cards
from .emergency import warning_context
from .symptom_intake import (
    EMERGENCY_GUIDANCE, FollowUp, IntakeResponse, QuestionId, SymptomIntake,
    emergency_result, summarize,
)


COLD_SOURCE = "https://www.nhs.uk/conditions/common-cold/"
INJURY_SOURCE = "https://www.nhs.uk/conditions/sprains-and-strains/"
FRACTURE_SOURCE = "https://www.nhs.uk/conditions/broken-leg/"
THROAT_SOURCE = "https://www.nhs.uk/symptoms/sore-throat/"

COLD_CARDS = {
    "rest": "Rest and drink water regularly.",
    "warm_drink": "A warm lemon and honey drink may soothe a sore throat in adults.",
    "pharmacist": "Ask a pharmacist which nonprescription options are suitable for you.",
}

COLD_SYMPTOMS = re.compile(
    r"\b(cough|coughing|sore throat|runny nose|blocked nose|stuffy nose|sneezing)\b"
)
BONE_OR_JOINT = re.compile(
    r"\b(bones?|joints?|knees?|ankles?|wrists?|elbows?|hips?|shoulders?|orthop(?:a)?edic(?:s)?)\b"
)
INJURY = re.compile(r"\b(fall|fell|twist(?:ed)?|sprain(?:ed)?|injur(?:y|ed)|accident)\b")
FRACTURE = re.compile(
    r"\b(fractur(?:e|ed)|broken (?:bone|arm|leg|wrist|ankle|hip|finger|toe|foot|hand)|"
    r"(?:can't|cannot|unable to) (?:walk|put weight on (?:it|my leg|my ankle)))\b"
)
INJURY_EMERGENCY = re.compile(
    r"\b(?:bone (?:is )?(?:sticking|poking) out|bone (?:is )?visible through the skin|"
    r"open fracture|(?:ankle|arm|leg|limb|wrist|knee|foot) (?:is |looks )?"
    r"(?:deformed|at an odd angle))\b"
)
THROAT_EMERGENCY = re.compile(r"\b(?:can't|cannot|unable to) swallow\b|\bstridor\b")
CONCERNING = re.compile(
    r"\b(worsen(?:s|ed|ing)?|getting worse|severe|rapidly swelling|"
    r"blood|bleeding|wheezing|persistent|"
    r"lasting (?:for )?weeks?|for (?:several|three|four|[3-9]) weeks?|"
    r"pregnant|immunocompromised|weakened immune system|baby|infant|child|toddler)\b"
)
OTHER_SYMPTOMS = re.compile(
    r"\b(fever|high temperature|rash|vomiting|diarrh(?:ea|oea)|abdominal pain|"
    r"headache|dizz(?:y|iness)|numb(?:ness)?|tingling|swelling|confusion|weakness)\b"
)
Route = Literal["emergency", "urgent_care", "orthopedics", "self_care", "summary", "clarify"]


class CareState(TypedDict, total=False):
    intake: SymptomIntake
    route: Route
    result: IntakeResponse
    allow_remote: bool


def clarify(result: IntakeResponse, question: QuestionId, prompt: str, reply: str) -> CareState:
    return {"route": "clarify", "result": result.model_copy(update={
        "status": "needs_clarification", "reply": reply, "summary": None,
        "reason": None, "follow_up": FollowUp(id=question, prompt=prompt),
    })}


def assess(state: CareState) -> CareState:
    intake = state["intake"]
    result = summarize(intake)
    words = " ".join((intake.message, intake.duration, intake.changes)).casefold()
    words = re.sub(r"[\s_\-]+", " ", words.replace("'", "'"))
    orthopedic = bool(BONE_OR_JOINT.search(words))
    injury = bool(INJURY.search(words))
    if result.status == "urgent":
        return {"route": "emergency", "result": result}
    if INJURY_EMERGENCY.search(words) or THROAT_EMERGENCY.search(words):
        source = THROAT_SOURCE if THROAT_EMERGENCY.search(words) else FRACTURE_SOURCE
        return {"route": "emergency", "result": emergency_result(source)}
    if any(warning_context(field) == "unclear" for field in (intake.message, intake.duration, intake.changes)):
        warning = intake.answers.get("warning_now")
        if warning is None:
            return clarify(
                result, "warning_now", "Is the possible emergency warning sign you mentioned happening now?",
                EMERGENCY_GUIDANCE,
            )
        if warning != "no":
            return {"route": "emergency", "result": emergency_result()}

    injury_answer = intake.answers.get("injury_function") if orthopedic and injury else None
    urgent_injury = bool(FRACTURE.search(words)) or (
        orthopedic and injury and bool(re.search(r"\b(?:numb(?:ness)?|tingling|heard a crack)\b", words))
    ) or injury_answer in {"no", "unsure"}
    if urgent_injury:
        return {"route": "urgent_care", "result": result.model_copy(update={
            "status": "seek_care",
            "reply": "Seek urgent in-person assessment for the injury. Look for a hospital that can assess injuries and arrange an X-ray if needed.",
            "care_label": "Hospital for urgent injury assessment",
            "maps_query": "hospital emergency department with orthopedics",
            "care_kind": "emergency",
            "source_url": INJURY_SOURCE,
            "reason": "The injury description or your answer about using the injured limb points to an in-person assessment.",
        })}

    if intake.severity == "worsening" or CONCERNING.search(words):
        return {"route": "urgent_care", "result": result.model_copy(update={
            "status": "seek_care",
            "reply": "Contact a healthcare professional promptly for guidance on where to be assessed.",
            "care_label": "Hospital with orthopedics" if orthopedic else "Hospital or urgent care",
            "maps_query": "hospital emergency department with orthopedics" if orthopedic else "hospital urgent care",
            "care_kind": "orthopedics_hospital" if orthopedic else "hospital",
            "reason": "Your description includes worsening symptoms or a factor that needs professional review.",
        })}

    if orthopedic and injury and injury_answer is None:
        return clarify(
            result, "injury_function", "Can you use the injured arm or put weight on the injured leg?",
            "One detail about using the injured limb will help us show the next care option.",
        )

    if orthopedic:
        return {"route": "orthopedics", "result": result.model_copy(update={
            "status": "seek_care",
            "reply": "An orthopedics clinic can assess bone and joint concerns. Contact the clinic to confirm it offers the care you need.",
            "care_label": "Orthopedics clinic or hospital",
            "maps_query": "orthopedic clinic or orthopedic hospital",
            "care_kind": "orthopedics",
            "reason": "Your description points to a bone or joint concern.",
        })}

    if COLD_SYMPTOMS.search(words) and not (OTHER_SYMPTOMS.search(words) or injury):
        answer = intake.answers.get("mild_adult") if intake.severity == "unsure" else "yes"
        if answer is None:
            return clarify(
                result, "mild_adult", "Are these mild symptoms in an adult?",
                "Home-care information in this app covers selected mild symptoms in adults.",
            )
        if answer == "yes":
            return {"route": "self_care", "result": result}
    return {"route": "summary", "result": result}


def choose_route(state: CareState) -> Route:
    return state["route"]


def add_self_care(state: CareState) -> CareState:
    order = rank_cards(COLD_CARDS) if state.get("allow_remote", True) else list(COLD_CARDS)
    symptoms = state["intake"].message.casefold()
    cards = [COLD_CARDS[key] for key in order if key != "warm_drink" or "sore throat" in symptoms]
    return {"result": state["result"].model_copy(update={
        "status": "self_care",
        "reply": "Here are general self-care options for the mild symptoms you selected. Contact a healthcare professional if symptoms worsen or you are unsure about home care.",
        "recommendations": cards,
        "source_url": COLD_SOURCE,
        "reason": "You described mild adult cold-like symptoms within the app's home-care scope.",
    })}


builder = StateGraph(CareState)
builder.add_node("assess", assess)
builder.add_node("self_care", add_self_care)
builder.add_edge(START, "assess")
builder.add_conditional_edges("assess", choose_route, {
    "emergency": END,
    "urgent_care": END,
    "orthopedics": END,
    "self_care": "self_care",
    "summary": END,
    "clarify": END,
})
builder.add_edge("self_care", END)
care_graph = builder.compile()


def recommend(intake: SymptomIntake, *, allow_remote: bool = True) -> IntakeResponse:
    return care_graph.invoke({"intake": intake, "allow_remote": allow_remote})["result"]
