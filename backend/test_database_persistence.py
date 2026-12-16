import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session

from backend.test_support import main as m
from backend.assign_legacy_data import assign_legacy_data


class DatabasePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name)
        self.url = "sqlite:///" + (self.base / "test.db").as_posix()
        self.engine = create_engine(self.url)
        self.addCleanup(self.engine.dispose)
        with self.engine.begin() as conn:
            conn.exec_driver_sql("""CREATE TABLE topics (
                id INTEGER PRIMARY KEY, title VARCHAR(255) NOT NULL, status VARCHAR(20) NOT NULL,
                created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)""")
            conn.exec_driver_sql("""INSERT INTO topics VALUES
                (12, 'legacy', 'completed', '2025-01-01 12:00:00', '2025-02-01 12:00:00')""")
            conn.exec_driver_sql("CREATE TABLE checkins (checkin_date DATE PRIMARY KEY)")
            conn.exec_driver_sql("INSERT INTO checkins VALUES ('2025-01-01'), ('2025-01-02')")
        m.initialize_schema(self.engine, m.Base.metadata)
        with Session(self.engine) as db:
            db.add_all([m.User(username="alice", password_hash="unused"),
                        m.User(username="bob", password_hash="unused")])
            db.commit()

    def test_upgrade_preserves_data_and_is_repeatable(self):
        m.initialize_schema(self.engine, m.Base.metadata)
        self.assertIn("ix_topics_user_id", {i["name"] for i in inspect(self.engine).get_indexes("topics")})
        with Session(self.engine) as db:
            old = db.get(m.Topic, 12)
            self.assertEqual((old.title, old.status, old.user_id), ("legacy", "completed", None))
            self.assertEqual(old.updated_at.isoformat(), "2025-02-01T12:00:00")
            self.assertEqual(len(db.scalars(text("SELECT checkin_date FROM checkins")).all()), 2)
            self.assertEqual(db.scalars(select(m.Checkin)).all(), [])

    def test_preview_and_one_time_assignment_persist_across_reconnect(self):
        with Session(self.engine) as db:
            alice = db.scalar(select(m.User).where(m.User.username == "alice"))
            bob = db.scalar(select(m.User).where(m.User.username == "bob"))
            alice_id, bob_id = alice.id, bob.id
            db.add(m.Checkin(user_id=alice_id, checkin_date=date(2025, 1, 1)))
            other = m.Topic(user_id=bob_id, title="belongs to Bob")
            db.add(other)
            db.commit()
            other_id = other.id
            result = assign_legacy_data(db, "ALICE")
            self.assertEqual((result["topics"], result["checkins"]), (1, 2))
            self.assertIsNone(db.get(m.Topic, 12).user_id)
            result = assign_legacy_data(db, "alice", apply=True, backup_dir=self.base)
            self.assertEqual(result["status"], "imported")
            backup = json.loads(Path(result["backup"]).read_text(encoding="utf-8"))
            self.assertIsNone(backup["topics"][0]["user_id"])
            self.assertEqual(backup["topics"][0]["id"], 12)
            self.assertEqual(len(backup["checkins"]), 2)
        self.engine.dispose()
        with Session(self.engine) as db:
            self.assertEqual(db.get(m.Topic, 12).user_id, alice_id)
            self.assertEqual(db.get(m.Topic, other_id).user_id, bob_id)
            self.assertEqual(len(db.scalars(select(m.Checkin)).all()), 2)
            self.assertEqual(assign_legacy_data(db, "bob", apply=True)["status"], "already_imported")
            self.assertIsNone(db.get(m.Checkin, (bob_id, date(2025, 1, 1))))

    def test_unknown_account_or_failed_backup_keeps_old_data_unassigned(self):
        with Session(self.engine) as db:
            with self.assertRaises(ValueError):
                assign_legacy_data(db, "unknown", apply=True, backup_dir=self.base)
            with self.assertRaises(OSError):
                assign_legacy_data(db, "alice", apply=True, backup_dir=self.base / "test.db")
        with Session(self.engine) as db:
            self.assertIsNone(db.get(m.Topic, 12).user_id)
            self.assertEqual(db.scalars(select(m.LegacyDataImport)).all(), [])


if __name__ == "__main__":
    unittest.main()
