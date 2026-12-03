"""Constrain LLM output to public education, with local medicine gates."""

import json
import unittest
from unittest.mock import patch

import httpx

from .services.care_flow import recommend
from .services.home_care import CATALOGUE
from .services.symptom_intake import SymptomIntake


class HomeCareTests(unittest.TestCase):
    def intake(self, **fields):
        return SymptomIntake(**{
            "message": "Mild sore throat", "severity": "mild_adult",
            "medicine_context": "none_reported", **fields,
        })

    def test_local_home_and_medicine_information(self):
        result = recommend(self.intake(), allow_remote=False)
        self.assertEqual(result.recommendation_source, "local")
        self.assertEqual(len(result.medicine_information), 1)
        self.assertIn("salt water", " ".join(result.recommendations))
        self.assertIn("not a prescription", result.medicine_note)
        self.assertIn("does not determine a dose", result.medicine_information[0].caution)

    def test_unknown_or_review_context_withholds_named_medicine(self):
        for context in ("unknown", "review_needed"):
            result = recommend(self.intake(medicine_context=context), allow_remote=False)
            self.assertFalse(result.medicine_information)
            self.assertIn("pharmacist", result.medicine_note)

    def test_reported_risk_overrides_none_reported_selection(self):
        for risk in ("liver condition", "kidney condition", "taking warfarin", "medicine allergy"):
            result = recommend(self.intake(changes=risk), allow_remote=False)
            self.assertFalse(result.medicine_information)

    def test_runny_nose_does_not_get_throat_or_pain_medicine_cards(self):
        result = recommend(self.intake(message="Mild runny nose"), allow_remote=False)
        self.assertFalse(result.medicine_information)
        self.assertNotIn("salt water", " ".join(result.recommendations))

    def test_emergency_and_worsening_skip_llm_and_medicine(self):
        with patch("backend.services.care_flow.plan_cards") as llm:
            for fields in ({"message": "I cannot breathe"}, {"severity": "worsening"},
                           {"message": "My child has a sore throat"}, {"message": "Knee joint pain"}):
                result = recommend(self.intake(**fields))
                self.assertFalse(result.medicine_information)
                self.assertIsNone(result.recommendation_source)
            llm.assert_not_called()

    def test_groq_response_contains_only_catalogue_text_and_no_private_input(self):
        order = list(reversed(CATALOGUE))
        payload = {"choices": [{"message": {"content": json.dumps({
            "order": order, "prescription": "Invented drug 999 mg",
        })}}]}
        response = httpx.Response(200, json=payload, request=httpx.Request("POST", "https://example.test"))
        with patch.dict("os.environ", {"GROQ_API_KEY": "fixture-only"}), patch(
            "backend.utils.groq_ranking.httpx.post", return_value=response
        ) as post:
            result = recommend(self.intake(message="PrivateExample mild sore throat"))
        self.assertEqual(result.recommendation_source, "groq")
        self.assertNotIn("Invented drug", result.model_dump_json())
        sent = json.dumps(post.call_args.kwargs["json"])
        self.assertNotIn("PrivateExample", sent)
        self.assertNotIn("none_reported", sent)

    def test_invalid_llm_output_reports_local_fallback(self):
        response = httpx.Response(200, json={"choices": [{"message": {"content": '{"order":["antibiotic"]}'}}]},
                                  request=httpx.Request("POST", "https://example.test"))
        with patch.dict("os.environ", {"GROQ_API_KEY": "fixture-only"}), patch(
            "backend.utils.groq_ranking.httpx.post", return_value=response
        ):
            result = recommend(self.intake())
        self.assertEqual(result.recommendation_source, "local")
        self.assertTrue(result.recommendations)


if __name__ == "__main__":
    unittest.main()
