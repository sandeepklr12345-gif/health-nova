"""Build a symptom summary and surface emergency guidance."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .emergency import has_warning_phrase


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


class SymptomIntake(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    duration: str = Field(default="", max_length=120)
    changes: str = Field(default="", max_length=250)
    warning_sign: bool = False
    severity: Literal["unsure", "mild_adult", "worsening"] = "unsure"

    @field_validator("message", "duration", "changes", mode="before")
    @classmethod
    def trim_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class IntakeResponse(BaseModel):
    status: Literal["urgent", "seek_care", "self_care", "summary"]
    reply: str
    limitation: str = LIMITATION
    summary: str | None = None
    source_url: str | None = None
    recommendations: list[str] = Field(default_factory=list)
    care_label: str | None = None
    maps_query: str | None = None
    care_kind: CareKind | None = None


def summarize(intake: SymptomIntake) -> IntakeResponse:
    fields = (intake.message, intake.duration, intake.changes)
    if intake.warning_sign or any(has_warning_phrase(field) for field in fields):
        return IntakeResponse(
            status="urgent", reply=EMERGENCY_GUIDANCE, source_url=SOURCE,
            care_kind="emergency",
        )

    lines = [f"Symptoms: {intake.message}"]
    if intake.duration:
        lines.append(f"Started: {intake.duration}")
    if intake.changes:
        lines.append(f"Changes: {intake.changes}")
    return IntakeResponse(
        status="summary",
        reply="You can share this summary with a healthcare professional.",
        summary="\n".join(lines),
    )
