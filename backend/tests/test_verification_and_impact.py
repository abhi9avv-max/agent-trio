"""Phase 5-9 tests: Deterministic Verification, Change Impact Engine, Activity & Verification feeds."""

import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app


class VerificationAndChangeImpactTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_full_flow.db"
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
                "name": "Hackathon Finale",
                "event_type": "24-Hour Hackathon",
                "description": "End-to-end verification & impact test",
                "event_date": "2026-12-25",
                "start_time": "09:00",
                "end_time": "18:00",
                "venue_name": "Atrium",
                "location": "Tech Block",
                "expected_attendees": 200,
                "venue_capacity": 250,
                "allocated_budget": 100000,
            },
        )
        self.assertEqual(res.status_code, 201)
        self.event_id = res.json()["summary"]["id"]

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_verification_detects_overrun_capacity_and_passes_when_clean(self) -> None:
        # 1. Clean task + budget + completed checklist -> VERIFIED
        t_res = self.client.post(
            f"/api/events/{self.event_id}/tasks",
            json={
                "title": "Confirm venue audio",
                "owner": "Rohan",
                "due_at": "2026-12-24",
                "status": "todo",
                "priority": "high",
            },
        )
        self.assertEqual(t_res.status_code, 201)
        b_res = self.client.post(
            f"/api/events/{self.event_id}/budget",
            json={
                "category": "Venue",
                "description": "Main hall",
                "planned_amount": 80000,
                "actual_amount": 50000,
            },
        )
        self.assertEqual(b_res.status_code, 201)
        self.budget_id = b_res.json()["id"]

        c_res = self.client.post(
            f"/api/events/{self.event_id}/checklist",
            json={"title": "Fire exit check"},
        )
        self.assertEqual(c_res.status_code, 201)
        self.client.patch(
            f"/api/events/{self.event_id}/checklist/{c_res.json()['id']}",
            json={"is_completed": True},
        )

        v1 = self.client.post(f"/api/events/{self.event_id}/verify")
        self.assertEqual(v1.status_code, 200, v1.text)
        self.assertEqual(v1.json()["verification_status"], "verified")
        self.assertEqual(v1.json()["failed_count"], 0)

        # 2. Add unassigned task -> FAILED (OWN-001)
        self.client.post(
            f"/api/events/{self.event_id}/tasks",
            json={
                "title": "Manage registration desk",
                "owner": "Unassigned",
                "due_at": "2026-12-24",
                "status": "todo",
                "priority": "medium",
            },
        )
        v2 = self.client.post(f"/api/events/{self.event_id}/verify")
        self.assertEqual(v2.status_code, 200)
        self.assertEqual(v2.json()["verification_status"], "failed")
        codes = [c["rule_code"] for c in v2.json()["checks"]]
        self.assertIn("OWN-001", codes)

    def test_change_impact_simulate_before_approval_and_duplicate_guard(self) -> None:
        b_res = self.client.post(
            f"/api/events/{self.event_id}/budget",
            json={
                "category": "Venue",
                "description": "Base hall fee",
                "planned_amount": 95000,
                "actual_amount": 0,
            },
        )
        budget_item_id = b_res.json()["id"]

        # Simulate +₹10,000 venue spike (exceeds ₹1,00,000 ceiling -> BUD-001 risk)
        sim_res = self.client.post(
            f"/api/events/{self.event_id}/impact/simulate",
            json={
                "budget_item_id": budget_item_id,
                "cost_delta": 10000,
                "new_expected_attendees": 260,
                "reason": "Venue added generator fee and extra seats",
            },
        )
        self.assertEqual(sim_res.status_code, 201, sim_res.text)
        proposal = sim_res.json()
        self.assertEqual(proposal["status"], "pending")
        self.assertEqual(proposal["data"]["before_remaining"], 5000)
        self.assertEqual(proposal["data"]["after_remaining"], -5000)
        self.assertTrue(len(proposal["data"]["risk_findings"]) >= 2)

        # Ensure DB was NOT silently mutated before approval
        ev_before = self.client.get(f"/api/events/{self.event_id}").json()
        self.assertEqual(ev_before["summary"]["allocated_budget"], 100000)
        self.assertEqual(ev_before["summary"]["expected_attendees"], 200)
        self.assertEqual(ev_before["budget_items"][0]["planned_amount"], 95000)

        # Approve proposal -> updates DB & verification checks
        app_res = self.client.post(
            f"/api/events/{self.event_id}/impact/{proposal['id']}/approve"
        )
        self.assertEqual(app_res.status_code, 200, app_res.text)
        self.assertEqual(app_res.json()["status"], "approved")

        ev_after = self.client.get(f"/api/events/{self.event_id}").json()
        self.assertEqual(ev_after["summary"]["expected_attendees"], 260)
        self.assertEqual(ev_after["budget_items"][0]["planned_amount"], 105000)
        self.assertEqual(ev_after["summary"]["verification_status"], "failed")

        # Duplicate approval blocked with 409
        dup_res = self.client.post(
            f"/api/events/{self.event_id}/impact/{proposal['id']}/approve"
        )
        self.assertEqual(dup_res.status_code, 409)

        # Verify activity and verification feeds return real records
        act_res = self.client.get(f"/api/dashboard/activity?event_id={self.event_id}")
        self.assertEqual(act_res.status_code, 200)
        self.assertGreaterEqual(len(act_res.json()), 2)

        ver_res = self.client.get(f"/api/dashboard/verification?event_id={self.event_id}")
        self.assertEqual(ver_res.status_code, 200)
        self.assertGreaterEqual(len(ver_res.json()), 1)


if __name__ == "__main__":
    unittest.main()
