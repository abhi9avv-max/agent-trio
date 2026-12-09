"""Phase 3B Event Workspace CRUD & 404 tests."""

import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app


class WorkspacePhase3BTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_phase3b.db"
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
                "name": "Phase 3B Test Fest",
                "event_type": "College Fest Mainstage",
                "description": "Workspace CRUD test",
                "event_date": "2026-12-28",
                "start_time": "10:00",
                "end_time": "18:00",
                "venue_name": "Main Quad",
                "location": "Campus Center",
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

    def test_tasks_crud_and_404(self) -> None:
        create_res = self.client.post(
            f"/api/events/{self.event_id}/tasks",
            json={
                "title": "Book sound engineer",
                "owner": "Kabir",
                "due_at": "2026-12-20",
                "status": "todo",
                "priority": "high",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        task_id = create_res.json()["id"]

        patch_res = self.client.patch(
            f"/api/events/{self.event_id}/tasks/{task_id}",
            json={"status": "in_progress", "owner": "Meera"},
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()["status"], "in_progress")
        self.assertEqual(patch_res.json()["owner"], "Meera")

        del_res = self.client.delete(f"/api/events/{self.event_id}/tasks/{task_id}")
        self.assertEqual(del_res.status_code, 204)

        missing_res = self.client.delete(f"/api/events/{self.event_id}/tasks/{task_id}")
        self.assertEqual(missing_res.status_code, 404)

    def test_budget_crud_preserves_original_budget(self) -> None:
        r1 = self.client.post(
            f"/api/events/{self.event_id}/budget",
            json={
                "category": "Venue",
                "description": "Stage & seating",
                "planned_amount": 60000,
                "actual_amount": 110000,
            },
        )
        self.assertEqual(r1.status_code, 201)
        item_id = r1.json()["id"]

        detail = self.client.get(f"/api/events/{self.event_id}").json()
        self.assertEqual(detail["summary"]["allocated_budget"], 100000)
        self.assertEqual(detail["summary"]["actual_expenditure"], 110000)

        del_res = self.client.delete(f"/api/events/{self.event_id}/budget/{item_id}")
        self.assertEqual(del_res.status_code, 204)

        self.assertEqual(
            self.client.delete(f"/api/events/{self.event_id}/budget/{item_id}").status_code,
            404,
        )

    def test_checklist_crud_and_404(self) -> None:
        r1 = self.client.post(
            f"/api/events/{self.event_id}/checklist",
            json={"title": "Verify fire exit signage"},
        )
        self.assertEqual(r1.status_code, 201)
        cid = r1.json()["id"]
        self.assertFalse(r1.json()["is_completed"])

        r2 = self.client.patch(
            f"/api/events/{self.event_id}/checklist/{cid}",
            json={"is_completed": True},
        )
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json()["is_completed"])

        self.assertEqual(
            self.client.delete(f"/api/events/{self.event_id}/checklist/{cid}").status_code,
            204,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/events/{self.event_id}/checklist/{cid}",
                json={"is_completed": False},
            ).status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
