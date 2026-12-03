"""Conservative prompts for a small set of emergency warning signs."""

import re
from unicodedata import normalize


WARNING_SIGNS = (
    "chest pain", "shortness of breath", "difficulty breathing",
    "trouble breathing", "struggling to breathe", "can't breathe",
    "cannot breathe", "not breathing", "severe bleeding",
    "uncontrolled bleeding", "won't stop bleeding", "unconscious",
    "unresponsive", "face drooping", "slurred speech", "heart attack",
    "suspected stroke",
)
WARNING_PATTERN = re.compile(
    r"\b(?:" + "|".join(map(re.escape, WARNING_SIGNS)) + r")\b"
)


def has_warning_phrase(text: str) -> bool:
    cleaned = normalize("NFKC", text).casefold().replace("’", "'")
    cleaned = re.sub(r"[\s_\-]+", " ", cleaned)
    return bool(WARNING_PATTERN.search(cleaned))
