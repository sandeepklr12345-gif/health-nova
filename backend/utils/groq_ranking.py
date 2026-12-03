"""Use Groq to order fixed, public self-care content."""

import json
import os
from dataclasses import dataclass
from typing import Literal

import httpx


URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-20b"


@dataclass(frozen=True)
class CardPlan:
    order: list[str]
    source: Literal["groq", "local"] = "local"


def plan_cards(cards: dict[str, str]) -> CardPlan:
    fallback = list(cards)
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        return CardPlan(fallback)

    try:
        response = httpx.post(
            URL,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": os.getenv("GROQ_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Order the provided public education cards from basic home care "
                            "to getting professional advice. Return JSON with one field, order. "
                            "Its value must be an array containing every card ID once."
                        ),
                    },
                    {"role": "user", "content": json.dumps(cards)},
                ],
                "response_format": {"type": "json_object"},
                "max_completion_tokens": 256,
            },
            timeout=4.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        order = json.loads(content)["order"]
        if (
            isinstance(order, list) and len(order) == len(fallback)
            and all(isinstance(item, str) for item in order)
            and set(order) == set(fallback)
        ):
            return CardPlan(order, "groq")
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        pass
    return CardPlan(fallback)


def rank_cards(cards: dict[str, str]) -> list[str]:
    """Compatibility helper for callers that only need the card IDs."""
    return plan_cards(cards).order
