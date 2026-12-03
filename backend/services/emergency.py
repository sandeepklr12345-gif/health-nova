"""Conservative prompts for a small set of emergency warning signs."""

import re
from typing import Literal
from unicodedata import normalize


WARNING_SIGNS = (
    "chest pain", "shortness of breath", "difficulty breathing",
    "trouble breathing", "struggling to breathe", "can't breathe",
    "cannot breathe", "not breathing", "severe bleeding",
    "cannot catch my breath", "can't catch my breath",
    "uncontrolled bleeding", "won't stop bleeding", "unconscious",
    "unresponsive", "face drooping", "slurred speech", "heart attack",
    "suspected stroke",
)
WARNING_PATTERN = re.compile(
    r"\b(?:" + "|".join(map(re.escape, WARNING_SIGNS)) + r")\b"
)
UNCERTAIN_PREFIX = re.compile(
    r"\b(?:no|without|denies|maybe|possibly|might have|not sure if(?: i have)?)"
    r"\s+(?:(?:any|current)\s+)?$"
)


def warning_context(text: str) -> Literal["present", "unclear", "absent"]:
    cleaned = normalize("NFKC", text).casefold().replace("'", "'")
    cleaned = re.sub(r"[\s_\-]+", " ", cleaned)
    matches = list(WARNING_PATTERN.finditer(cleaned))
    if any(not UNCERTAIN_PREFIX.search(cleaned[:match.start()]) for match in matches):
        return "present"
    return "unclear" if matches else "absent"
