"""Phase 3A backend integration & validation tests using unittest + FastAPI TestClient."""

import os
import tempfile
import unittest
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.database import Base, ensure_sqlite_migrations, get_db
from app.main import app


class EventsPhase3ATestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_phase3a.db"
        self.db_url = f"sqlite:///{self.db_path.as_posix()}"
        self.engine = create_engine(
            self.db_url, connect_args={"check_same_thread": False}
        )
        self.TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )
        Base.metadata.create_all(bind=self.engine)

        # Seed demo data into temp DB
        from app.seed import seed_demo_data_if_empty

        with self.TestingSessionLocal() as db:
            seed_demo_data_if_empty(db)

        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.tmpdir.cleanup()

    def _valid_payload(self) -> dict[str, object]:
        return {
            "name": "Winter Tech Symposium 2026",
            "event_type": "Symposium / Seminar",
            "description": "Inter-department engineering talks and poster session.",
            "event_date": "2026-12-22",
            "start_time": "10:00",
            "end_time": "16:30",
            "venue_name": "Main Auditorium",
            "location": "North Academic Block",
            "expected_attendees": 280,
            "venue_capacity": 350,
            "allocated_budget": 95000,
            "special_requirements": "2 wireless lapel mics, recording feed",
            "additional_notes": "Faculty dean keynote at 10:15",
        }

    def test_1_valid_event_creation_and_empty_operational_lists(self) -> None:
        res = self.client.post("/api/events", json=self._valid_payload())
        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        summary = body["summary"]
        self.assertIsInstance(summary["id"], int)
        self.assertEqual(summary["name"], "Winter Tech Symposium 2026")
        self.assertEqual(summary["status"], "planning")
        self.assertEqual(summary["verification_status"], "needs_review")
        self.assertEqual(summary["venue_name"], "Main Auditorium")
        self.assertEqual(summary["location"], "North Academic Block")
        self.assertEqual(summary["allocated_budget"], 95000)
        self.assertEqual(summary["actual_expenditure"], 0)
        self.assertFalse(summary["is_demo_seed"])
        self.assertTrue(summary["created_at"])
        self.assertTrue(summary["updated_at"])
        self.assertEqual(body["tasks"], [])
        self.assertEqual(body["budget_items"], [])
        self.assertEqual(body["milestones"], [])

    def test_2_missing_required_fields_rejected(self) -> None:
        res = self.client.post("/api/events", json={"name": "Incomplete"})
        self.assertEqual(res.status_code, 422)

    def test_3_invalid_date_and_time_rejected(self) -> None:
        bad_date = self._valid_payload()
        bad_date["event_date"] = "2026-02-30"
        res_date = self.client.post("/api/events", json=bad_date)
        self.assertEqual(res_date.status_code, 422)

        bad_time = self._valid_payload()
        bad_time["start_time"] = "25:99"
        res_time = self.client.post("/api/events", json=bad_time)
        self.assertEqual(res_time.status_code, 422)

    def test_4_end_time_before_or_equal_start_time_rejected(self) -> None:
        payload = self._valid_payload()
        payload["start_time"] = "16:00"
        payload["end_time"] = "14:00"
        res = self.client.post("/api/events", json=payload)
        self.assertEqual(res.status_code, 422)
        self.assertIn("End time must be after start time", res.text)

    def test_5_attendees_exceeding_capacity_rejected(self) -> None:
        payload = self._valid_payload()
        payload["expected_attendees"] = 400
        payload["venue_capacity"] = 350
        res = self.client.post("/api/events", json=payload)
        self.assertEqual(res.status_code, 422)
        self.assertIn("cannot exceed venue capacity", res.text)

    def test_6_invalid_budget_rejected(self) -> None:
        for bad_budget in (0, -5000):
            payload = self._valid_payload()
            payload["allocated_budget"] = bad_budget
            res = self.client.post("/api/events", json=payload)
            self.assertEqual(res.status_code, 422)

    def test_7_persistence_after_engine_restart_and_get_endpoints(self) -> None:
        create_res = self.client.post("/api/events", json=self._valid_payload())
        self.assertEqual(create_res.status_code, 201)
        created_id = create_res.json()["summary"]["id"]

        # Simulate backend restart: dispose engine and create brand-new engine + session factory
        self.engine.dispose()
        restarted_engine = create_engine(
            self.db_url, connect_args={"check_same_thread": False}
        )
        restarted_session = sessionmaker(
            autocommit=False, autoflush=False, bind=restarted_engine
        )

        def override_restarted_db():
            db = restarted_session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_restarted_db
        try:
            list_res = self.client.get("/api/events")
            self.assertEqual(list_res.status_code, 200)
            ids = [ev["id"] for ev in list_res.json()]
            self.assertIn(created_id, ids)

            detail_res = self.client.get(f"/api/events/{created_id}")
            self.assertEqual(detail_res.status_code, 200)
            self.assertEqual(
                detail_res.json()["summary"]["name"], "Winter Tech Symposium 2026"
            )

            # Verify dashboard metrics & demo events remain intact + include new planning event
            dash_res = self.client.get("/api/dashboard")
            self.assertEqual(dash_res.status_code, 200)
            dash = dash_res.json()
            self.assertEqual(dash["metrics"]["active_events"], 4)
            self.assertEqual(dash["metrics"]["total_allocated_budget"], 422000)
            self.assertEqual(len(dash["attention_queue"]), 4)
        finally:
            restarted_engine.dispose()

    def test_8_safe_sqlite_migration_preserves_existing_rows(self) -> None:
        legacy_path = Path(self.tmpdir.name) / "legacy.db"
        legacy_engine = create_engine(
            f"sqlite:///{legacy_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )
        with legacy_engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE events (
                        id INTEGER PRIMARY KEY,
                        code VARCHAR(24) UNIQUE,
                        name VARCHAR(200) NOT NULL,
                        event_type VARCHAR(80) NOT NULL,
                        event_date VARCHAR(32) NOT NULL,
                        start_time VARCHAR(16) NOT NULL,
                        end_time VARCHAR(16) NOT NULL,
                        location VARCHAR(200) NOT NULL,
                        allocated_budget INTEGER NOT NULL,
                        expected_attendees INTEGER NOT NULL,
                        venue_capacity INTEGER,
                        description TEXT DEFAULT '',
                        special_requirements TEXT DEFAULT '',
                        status VARCHAR(32) DEFAULT 'active',
                        verification_status VARCHAR(32) DEFAULT 'needs_review',
                        is_demo_seed BOOLEAN DEFAULT 0,
                        created_at DATETIME
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO events (id, code, name, event_type, event_date, start_time, end_time,
                        location, allocated_budget, expected_attendees, status, verification_status, is_demo_seed)
                    VALUES (1, 'FEST-201', 'Legacy Demo Fest', 'Fest', '2026-12-18', '17:00', '22:00',
                        'Amphitheatre', 185000, 1000, 'active', 'failed', 1)
                    """
                )
            )

        ensure_sqlite_migrations(legacy_engine)
        with legacy_engine.begin() as conn:
            cols = {row[1] for row in conn.execute(text("PRAGMA table_info(events)")).fetchall()}
            self.assertTrue({"venue_name", "additional_notes", "updated_at"}.issubset(cols))
            row = conn.execute(text("SELECT venue_name FROM events WHERE id = 1")).fetchone()
            self.assertEqual(row[0], "Amphitheatre")
        legacy_engine.dispose()


if __name__ == "__main__":
    unittest.main()
