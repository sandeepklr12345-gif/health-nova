"""Build a symptom summary and surface emergency guidance."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .emergency import warning_context


LIMITATION = (
    "Health Nova helps you prepare a symptom summary. It cannot diagnose a "
    "condition or rule out an emergency."
)
EMERGENCY_GUIDANCE = (
    "If these symptoms are happening now or you suspect an emergency, "
    "call your local emergency services immediately. Do not wait for this app."
)
SOURCE = "https://www.nwas.nhs.uk/services/urgent-and-emergency-care-999/when-to-call-999/"
CareKind = Literal["emergency", "orthopedics", "orthopedics_hospital", "hospital"]
QuestionId = Literal["warning_now", "mild_adult", "injury_function"]
Answer = Literal["yes", "no", "unsure"]


class FollowUp(BaseModel):
    id: QuestionId
    prompt: str


class SymptomIntake(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    duration: str = Field(default="", max_length=120)
    changes: str = Field(default="", max_length=250)
    warning_sign: bool = False
    severity: Literal["unsure", "mild_adult", "worsening"] = "unsure"
    medicine_context: Literal["unknown", "review_needed", "none_reported"] = "unknown"
    answers: dict[QuestionId, Answer] = Field(default_factory=dict)

    @field_validator("message", "duration", "changes", mode="before")
    @classmethod
    def trim_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class MedicineInformation(BaseModel):
    title: str
    information: str
    caution: str
    source_url: str


class IntakeResponse(BaseModel):
    status: Literal["urgent", "seek_care", "self_care", "summary", "needs_clarification"]
    reply: str
    limitation: str = LIMITATION
    summary: str | None = None
    source_url: str | None = None
    recommendations: list[str] = Field(default_factory=list)
    medicine_information: list[MedicineInformation] = Field(default_factory=list)
    medicine_note: str | None = None
    recommendation_source: Literal["groq", "local"] | None = None
    care_label: str | None = None
    maps_query: str | None = None
    care_kind: CareKind | None = None
    reason: str | None = None
    follow_up: FollowUp | None = None


def emergency_result(source: str = SOURCE) -> IntakeResponse:
    return IntakeResponse(
        status="urgent", reply=EMERGENCY_GUIDANCE, source_url=source,
        care_kind="emergency", reason="A possible emergency warning sign was reported.",
    )


def summarize(intake: SymptomIntake) -> IntakeResponse:
    fields = (intake.message, intake.duration, intake.changes)
    if intake.warning_sign or any(warning_context(field) == "present" for field in fields):
        return emergency_result()

    lines = [f"Symptoms: {intake.message}"]
    if intake.duration:
        lines.append(f"Started: {intake.duration}")
    if intake.changes:
        lines.append(f"Changes: {intake.changes}")
    return IntakeResponse(
        status="summary",
        reply="You can share this summary with a healthcare professional.",
        reason="The available answers did not identify a specific care pathway.",
        summary="\n".join(lines),
    )
