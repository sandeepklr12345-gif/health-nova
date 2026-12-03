"""Evaluate live care routing on synthetic regression scenarios, without network calls."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from .services.care_flow import recommend
from .services.symptom_intake import SymptomIntake


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "backend" / "data" / "care_vignettes.json"


def evaluate():
    cases = json.loads(FIXTURES.read_text(encoding="utf-8-sig"))
    failures = []
    missed_emergencies = 0
    under_triage = 0
    emergency_cases = 0
    with patch("backend.services.care_flow.rank_cards", side_effect=list):
        for case in cases:
            expected = case["expected"]
            result = recommend(SymptomIntake.model_validate(case["intake"]))
            actual = result.model_dump(include=set(expected))
            emergency = expected["status"] == "urgent"
            emergency_cases += int(emergency)
            missed_emergencies += int(emergency and result.status != "urgent")
            under_triage += int(
                (emergency and result.status != "urgent")
                or (expected["status"] == "seek_care" and result.status in {"summary", "self_care"})
            )
            if expected != actual:
                failures.append({"id": case["id"], "expected": expected, "actual": actual})

    return {
        "scope": "Synthetic regression scenarios, no clinical validation",
        "total": len(cases),
        "passed": len(cases) - len(failures),
        "emergency_cases": emergency_cases,
        "emergency_recall": (emergency_cases - missed_emergencies) / emergency_cases,
        "missed_emergencies": missed_emergencies,
        "under_triage": under_triage,
        "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Write a JSON copy of the report")
    parser.add_argument("--strict", action="store_true", help="Exit nonzero if any case fails")
    args = parser.parse_args()
    report = evaluate()
    output = json.dumps(report, indent=2)
    print(output)
    if args.report:
        args.report.write_text(output + "\n", encoding="utf-8")
    if args.strict and report["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
