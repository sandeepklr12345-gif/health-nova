"""Source-backed adult cold education. No generated prescriptions or doses."""

import re

from .symptom_intake import MedicineInformation, SymptomIntake


COLD_SOURCE = "https://www.nhs.uk/conditions/common-cold/"
PARACETAMOL_SOURCE = "https://www.nhs.uk/medicines/paracetamol-for-adults/"
# The complete public catalogue is sent on every eligible request, never symptoms
# or the user's medicine-context answers. Eligibility is enforced locally.
HOME_CARDS = {
    "rest": "Rest and drink water regularly.",
    "warm_drink": "A warm lemon and honey drink may soothe a sore throat in adults.",
    "salt_water": "Adults can try gargling salt water to soothe a sore throat.",
    "pharmacist": "Ask a pharmacist which nonprescription options are suitable for you.",
}
PARACETAMOL = MedicineInformation(
    title="Paracetamol: information to discuss with a pharmacist",
    information="Paracetamol can relieve sore-throat pain in adults. This is general information, not a recommendation that it is suitable for you.",
    caution="Ask a pharmacist to check suitability and the product leaflet. Do not combine products containing paracetamol. Liver or kidney conditions, allergies, alcohol use, other medicines, and body weight can affect its use. This app does not determine a dose.",
    source_url=PARACETAMOL_SOURCE,
)
CATALOGUE = {**HOME_CARDS, "paracetamol": PARACETAMOL.information}
MEDICINE_NOTE = (
    "Medicine information is not a prescription. A pharmacist must check suitability, "
    "interactions and the product instructions. Prescription treatment requires a clinician."
)
RISK_MENTION = re.compile(
    r"\b(pregnan\w*|breastfeed\w*|allerg\w*|liver|kidney|alcohol|warfarin|"
    r"medication\w*|medicines?|tablets?|diabet\w*|asthma|chronic|underweight)\b"
)


def eligible_information(intake: SymptomIntake, order: list[str]):
    words = " ".join((intake.message, intake.duration, intake.changes)).casefold()
    sore_throat = "sore throat" in re.sub(r"[\s_-]+", " ", words)
    home = [HOME_CARDS[key] for key in order if key in HOME_CARDS
            and (key not in {"warm_drink", "salt_water"} or sore_throat)]
    medicines = []
    note = MEDICINE_NOTE
    if intake.medicine_context == "none_reported" and not RISK_MENTION.search(words):
        if sore_throat and "paracetamol" in order:
            medicines = [PARACETAMOL.model_copy()]
    else:
        note = "Your medicine-safety details need a pharmacist's review before choosing a medicine. " + note
    return home, medicines, note
