"""Phase 4 Mastermind AI integration, validation, and approval tests."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.database import Base, get_db
from app.main import app


class MastermindPhase4TestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_phase4.db"
        self.engine = create_engine(
            f"sqlite:///{self.db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )
        self.Session = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        Base.metadata.create_all(bind=self.engine)

        def override_get_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

        res = self.client.post(
            "/api/events",
            json={
                "name": "Mastermind Demo Fest",
                "event_type": "College Fest Mainstage",
                "description": "Stage showcase",
                "event_date": "2026-12-29",
                "start_time": "17:00",
                "end_time": "22:00",
                "venue_name": "Open Amphitheatre",
                "location": "Main Campus",
                "expected_attendees": 500,
                "venue_capacity": 600,
                "allocated_budget": 120000,
            },
        )
        self.assertEqual(res.status_code, 201)
        self.event_id = res.json()["summary"]["id"]

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_1_missing_api_key_uses_demo_mode_and_does_not_commit(self) -> None:
        with patch.dict(os.environ, {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": ""}, clear=False):
            demo_settings = Settings()
        with patch("app.routers.events.get_settings", return_value=demo_settings):
            gen_res = self.client.post(f"/api/events/{self.event_id}/mastermind/generate")
            self.assertEqual(gen_res.status_code, 201, gen_res.text)
            body = gen_res.json()
            self.assertTrue(body["is_demo"])
            self.assertEqual(body["source"], "demo")
            self.assertEqual(body["status"], "pending")

            # Verify tasks & budget_items remain empty before approval
            detail = self.client.get(f"/api/events/{self.event_id}").json()
            self.assertEqual(detail["tasks"], [])
            self.assertEqual(detail["budget_items"], [])

    def test_2_approve_saves_tasks_and_budget_and_blocks_duplicate(self) -> None:
        with patch.dict(os.environ, {"LLM_PROVIDER": "demo", "GEMINI_API_KEY": ""}, clear=False):
            demo_settings = Settings()
        with patch("app.routers.events.get_settings", return_value=demo_settings):
            gen_res = self.client.post(f"/api/events/{self.event_id}/mastermind/generate")
            self.assertEqual(gen_res.status_code, 201)
            plan_id = gen_res.json()["id"]
            expected_tasks = len(gen_res.json()["plan"]["tasks"])
            expected_budget = len(gen_res.json()["plan"]["budget_allocations"])

            # Approve first time -> commits to SQLite
            app_res = self.client.post(
                f"/api/events/{self.event_id}/mastermind/plans/{plan_id}/approve"
            )
            self.assertEqual(app_res.status_code, 200, app_res.text)
            self.assertEqual(app_res.json()["tasks_added"], expected_tasks)
            self.assertEqual(app_res.json()["budget_items_added"], expected_budget)
            self.assertEqual(app_res.json()["plan"]["status"], "approved")

            detail = self.client.get(f"/api/events/{self.event_id}").json()
            self.assertEqual(len(detail["tasks"]), expected_tasks)
            self.assertEqual(len(detail["budget_items"]), expected_budget)

            # Duplicate approval -> 409 Conflict & no extra rows
            dup_res = self.client.post(
                f"/api/events/{self.event_id}/mastermind/plans/{plan_id}/approve"
            )
            self.assertEqual(dup_res.status_code, 409)
            detail_after = self.client.get(f"/api/events/{self.event_id}").json()
            self.assertEqual(len(detail_after["tasks"]), expected_tasks)
            self.assertEqual(len(detail_after["budget_items"]), expected_budget)

    def test_3_live_gemini_generation_success(self) -> None:
        sample_ai_payload = {
            "event_strategy": "Focused single-stage execution with early vendor lock.",
            "tasks": [
                {
                    "title": "Rig main stage lighting",
                    "description": "Test DMX universe",
                    "priority": "high",
                    "deadline": "2026-12-27",
                    "owner_role": "Lighting Lead",
                }
            ],
            "budget_allocations": [
                {
                    "category": "Stage & Rig",
                    "description": "Truss and sound",
                    "planned_amount": 80000,
                }
            ],
            "preparation_timeline": [
                {
                    "phase_label": "Load-in",
                    "timeframe": "2026-12-28",
                    "milestone": "Stage rigged",
                }
            ],
            "potential_risks": [
                {
                    "title": "Rain delay",
                    "severity": "medium",
                    "mitigation": "Canopy tarps on standby",
                }
            ],
        }

        class FakeModels:
            def generate_content(self, **_kwargs):
                return SimpleNamespace(text=json.dumps(sample_ai_payload))

        class FakeClient:
            def __init__(self, **_kwargs):
                self.models = FakeModels()

        with patch.dict(
            os.environ,
            {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "fake-secret-key", "GEMINI_MODEL": "gemini-2.5-flash"},
            clear=False,
        ):
            live_settings = Settings()

        with (
            patch("app.routers.events.get_settings", return_value=live_settings),
            patch("google.genai.Client", FakeClient),
        ):
            res = self.client.post(f"/api/events/{self.event_id}/mastermind/generate")
            self.assertEqual(res.status_code, 201, res.text)
            body = res.json()
            self.assertFalse(body["is_demo"])
            self.assertEqual(body["source"], "gemini")
            self.assertEqual(body["model_name"], "gemini-2.5-flash")

    def test_4_invalid_ai_json_returns_502(self) -> None:
        class BadModels:
            def generate_content(self, **_kwargs):
                return SimpleNamespace(text="{not valid json")

        class BadClient:
            def __init__(self, **_kwargs):
                self.models = BadModels()

        with patch.dict(
            os.environ,
            {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "fake-secret-key"},
            clear=False,
        ):
            live_settings = Settings()

        with (
            patch("app.routers.events.get_settings", return_value=live_settings),
            patch("google.genai.Client", BadClient),
        ):
            res = self.client.post(f"/api/events/{self.event_id}/mastermind/generate")
            self.assertEqual(res.status_code, 502)
            self.assertIn("invalid structured JSON", res.text)

    def test_5_api_failure_redacts_key_and_returns_502(self) -> None:
        class FailingModels:
            def generate_content(self, **_kwargs):
                raise RuntimeError("403 Forbidden for key super-secret-xyz")

        class FailingClient:
            def __init__(self, **_kwargs):
                self.models = FailingModels()

        with patch.dict(
            os.environ,
            {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "super-secret-xyz"},
            clear=False,
        ):
            live_settings = Settings()

        with (
            patch("app.routers.events.get_settings", return_value=live_settings),
            patch("google.genai.Client", FailingClient),
        ):
            res = self.client.post(f"/api/events/{self.event_id}/mastermind/generate")
            self.assertEqual(res.status_code, 502)
            self.assertNotIn("super-secret-xyz", res.text)
            self.assertIn("[REDACTED]", res.text)


if __name__ == "__main__":
    unittest.main()
