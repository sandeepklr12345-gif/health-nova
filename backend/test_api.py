"""HTTP regressions with a temporary database and no external requests."""

from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from . import accounts
from .app import app
from .services.nearby_care import NearbyUnavailable


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        directory = self.stack.enter_context(TemporaryDirectory())
        self.stack.enter_context(patch.object(accounts, "DB_PATH", Path(directory) / "accounts.db"))
        self.remote = self.stack.enter_context(patch(
            "httpx.post", side_effect=AssertionError("Unexpected external request")
        ))
        self.client = self.stack.enter_context(TestClient(app))
        self.credentials = {"email": "demo@example.test", "password": "test-password-123"}

    def login(self):
        self.assertEqual(self.client.post("/signup", json=self.credentials).status_code, 201)
        response = self.client.post("/login", json=self.credentials)
        self.assertEqual(response.status_code, 200)
        return response

    def test_pages_and_assets(self):
        for path in ("/", "/login.html", "/signup.html", "/chatbot.html",
                     "/assets/app.js", "/assets/nearby.js", "/assets/style.css", "/health"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/accounts.html").status_code, 404)

    def test_account_lifecycle_and_cookie(self):
        response = self.login()
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=lax", response.headers["set-cookie"])
        token = self.client.cookies[accounts.COOKIE]
        response = self.client.get("/session")
        self.assertEqual(response.json()["email"], self.credentials["email"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.client.post("/logout").status_code, 204)
        self.assertEqual(self.client.get("/session").status_code, 401)
        self.assertIsNone(accounts.current_email(token))

    def test_duplicate_account_and_incorrect_password(self):
        self.login()
        self.assertEqual(self.client.post("/signup", json=self.credentials).status_code, 409)
        wrong = {**self.credentials, "password": "incorrect-password"}
        self.assertEqual(self.client.post("/login", json=wrong).status_code, 401)

    def test_expired_session_and_rotation(self):
        self.login()
        old = self.client.cookies[accounts.COOKIE]
        self.client.post("/login", json=self.credentials)
        self.assertIsNone(accounts.current_email(old))
        with patch("backend.accounts.time.time", return_value=10**12):
            self.assertEqual(self.client.get("/session").status_code, 401)

    def test_validation_does_not_echo_credentials(self):
        response = self.client.post("/signup", json={"email": "invalid", "password": "short-secret"})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("short-secret", response.text)
        for body in ({"message": " "}, {"message": "x" * 1501},
                     {"message": "test", "answers": {"unknown": "yes"}}):
            self.assertEqual(self.client.post("/chat", json=body).status_code, 422)
        response = self.client.post("/care/nearby", json={"latitude": 91, "longitude": 0, "kind": "hospital"})
        self.assertEqual(response.status_code, 422)

    def test_cross_origin_mutations_rejected(self):
        for path, body in (("/signup", self.credentials), ("/login", self.credentials),
                           ("/logout", {}), ("/chat", {"message": "runny nose"}),
                           ("/care/nearby", {"latitude": 0, "longitude": 0, "kind": "hospital"})):
            response = self.client.post(path, json=body, headers={"Origin": "https://other.example"})
            self.assertEqual(response.status_code, 403)

    def test_guest_followup_and_emergency(self):
        response = self.client.post("/chat", json={"message": "Mild runny nose"})
        self.assertEqual(response.json()["follow_up"]["id"], "mild_adult")
        response = self.client.post("/chat", json={"message": "Mild runny nose", "answers": {"mild_adult": "yes"}})
        self.assertEqual(response.json()["status"], "self_care")
        self.assertEqual(response.headers["cache-control"], "no-store")
        response = self.client.post("/chat", json={"message": "I cannot breathe"})
        self.assertEqual(response.json()["care_kind"], "emergency")
        self.remote.assert_not_called()

    def test_guest_nearby_never_contacts_provider(self):
        response = self.client.post("/care/nearby", json={
            "latitude": 0, "longitude": 0, "kind": "hospital", "include_road_eta": True,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["directory"], "local_only")
        self.remote.assert_not_called()

    def test_provider_failure_is_actionable(self):
        with patch("backend.app.find_nearby", side_effect=NearbyUnavailable("Directory unavailable.")):
            response = self.client.post("/care/nearby", json={"latitude": 0, "longitude": 0, "kind": "hospital"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "Directory unavailable.")


if __name__ == "__main__":
    unittest.main()
