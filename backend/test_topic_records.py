import unittest
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.test_support import main as m


class TopicRecordsTests(unittest.TestCase):
    def setUp(self):
        m.Base.metadata.drop_all(m.engine)
        m.Base.metadata.create_all(m.engine)
        self.alice = self.client()
        self.bob = self.client()
        self.alice_id = self.register_login(self.alice, "alice")
        self.bob_id = self.register_login(self.bob, "bob")

    def client(self):
        client = TestClient(m.app, headers={"Origin": "http://127.0.0.1:5173"})
        self.addCleanup(client.close)
        return client

    def register_login(self, client, username):
        payload = {"username": username, "password": "test-password-123"}
        response = client.post("/auth/register", json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        user_id = response.json()["id"]
        self.assertEqual(client.post("/auth/login", json=payload).status_code, 200)
        return user_id

    def create(self, client, title="React"):
        response = client.post("/topic-records", json={"title": title})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def test_health_check_reports_database_availability(self):
        response = self.alice.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_oversize_title_is_rejected_without_changing_existing_data(self):
        topic_id = self.create(self.alice, "keep this title")
        self.assertEqual(self.alice.post("/topic-records", json={"title": "x" * 256}).status_code, 422)
        self.assertEqual(self.alice.put(f"/topic-records/{topic_id}", json={"title": "x" * 256}).status_code, 422)
        self.assertEqual(self.alice.get(f"/topic-records/{topic_id}").json()["title"], "keep this title")
        self.assertEqual(self.alice.get("/topic-records/count").json(), 1)

    def test_duplicate_registration_and_wrong_password(self):
        guest = self.client()
        duplicate = guest.post("/auth/register", json={"username": "ALICE", "password": "another-password"})
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(guest.post("/auth/login", json={"username": "alice", "password": "wrong"}).status_code, 401)
        self.assertEqual(guest.get("/auth/me").status_code, 401)
        self.assertEqual(self.alice.get("/auth/me").status_code, 200)

    def test_recover_password_preserves_records_and_revokes_only_owners_sessions(self):
        topic_id = self.create(self.alice)
        other_device = self.client()
        old = {"username": "alice", "password": "test-password-123"}
        self.assertEqual(other_device.post("/auth/login", json=old).status_code, 200)
        guest = self.client()
        generate = {"current_password": old["password"]}
        self.assertEqual(guest.post("/auth/recovery-code", json=generate).status_code, 401)
        self.assertEqual(self.alice.post("/auth/recovery-code",
                                        json={"current_password": "wrong"}).status_code, 400)
        first = self.alice.post("/auth/recovery-code", json=generate).json()["recovery_code"]
        issued = self.alice.post("/auth/recovery-code", json=generate)
        self.assertEqual(issued.headers["cache-control"], "no-store")
        code = issued.json()["recovery_code"]
        with m.SessionLocal() as db:
            self.assertEqual(db.get(m.RecoveryCode, self.alice_id).code_hash, m.hash_token(code))

        def reset(username, recovery_code, **kwargs):
            return guest.post("/auth/reset-password", json={
                "username": username, "recovery_code": recovery_code, "new_password": "updated-password",
            }, **kwargs)

        invalid = reset("alice", first)
        self.assertEqual(invalid.status_code, 400)
        for username in ("bob", "unknown"):
            denied = reset(username, code)
            self.assertEqual((denied.status_code, denied.json()), (400, invalid.json()))
        self.assertEqual(reset("alice", code, headers={"Origin": "https://other.example"}).status_code, 403)
        self.assertEqual(reset("ALICE", code).status_code, 200)
        self.assertEqual(reset("alice", code).status_code, 400)
        for client in (self.alice, other_device, guest):
            self.assertEqual(client.get("/auth/me").status_code, 401)
        self.assertEqual(self.bob.get("/auth/me").status_code, 200)
        self.assertEqual(guest.post("/auth/login", json=old).status_code, 401)
        logged_in = guest.post("/auth/login", json={"username": "alice", "password": "updated-password"})
        self.assertEqual(logged_in.json()["id"], self.alice_id)
        self.assertEqual(guest.get(f"/topic-records/{topic_id}").status_code, 200)

    def test_all_business_endpoints_require_login(self):
        anonymous = self.client()
        routes = [
            ("GET", "/topic-records/count", None),
            ("GET", "/dashboard-stats", None),
            ("GET", "/topic-records", None),
            ("POST", "/topic-records", {"title": "x"}),
            ("GET", "/topic-records/1", None),
            ("PUT", "/topic-records/1", {"title": "x"}),
            ("PATCH", "/topic-records/1/status", {"status": "completed"}),
            ("DELETE", "/topic-records/1", None),
            ("GET", "/topics", None),
            ("POST", "/topics", {"title": "x"}),
            ("GET", "/topics/0", None),
            ("PUT", "/topics/0", {"title": "x"}),
            ("DELETE", "/topics/0", None),
            ("GET", "/checkins/today", None),
            ("POST", "/checkins/today", None),
        ]
        for method, path, payload in routes:
            with self.subTest(method=method, path=path):
                response = anonymous.request(method, path, json=payload)
                self.assertEqual(response.status_code, 401, response.text)

    def test_lists_search_counts_and_stats_are_per_user(self):
        topic_id = self.create(self.alice, "  React  ")
        self.create(self.alice, "Python")
        self.create(self.bob, "React")
        self.alice.patch(f"/topic-records/{topic_id}/status", json={"status": "completed"})
        alice_rows = self.alice.get("/topic-records?keyword=REACT").json()
        self.assertEqual(alice_rows, [{"id": topic_id, "title": "React", "status": "completed"}])
        self.assertEqual(self.alice.get("/topic-records/count").json(), 2)
        self.assertEqual(self.bob.get("/topic-records/count").json(), 1)
        self.assertEqual(self.alice.get("/dashboard-stats").json(),
                         {"total": 2, "completed": 1, "in_progress": 0})
        self.assertEqual(self.bob.get("/dashboard-stats").json(),
                         {"total": 1, "completed": 0, "in_progress": 0})
        self.assertEqual(self.bob.get("/topic-records?keyword=Python").json(), [])
        response = self.alice.get("/topic-records")
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_other_account_cannot_read_edit_status_or_delete_by_id(self):
        topic_id = self.create(self.alice)
        for method, suffix, payload in [
            ("GET", "", None), ("PUT", "", {"title": "stolen"}),
            ("PATCH", "/status", {"status": "completed"}), ("DELETE", "", None),
        ]:
            with self.subTest(method=method):
                response = self.bob.request(method, f"/topic-records/{topic_id}{suffix}", json=payload)
                self.assertEqual(response.status_code, 404)
        self.assertEqual(self.alice.get(f"/topic-records/{topic_id}").json(),
                         {"id": topic_id, "title": "React", "status": "not_started"})

    def test_owner_is_from_session_not_request(self):
        response = self.bob.post("/topic-records", json={"title": "mine", "user_id": self.alice_id})
        self.assertEqual(response.status_code, 201)
        topic_id = response.json()["id"]
        self.bob.put(f"/topic-records/{topic_id}", json={"title": "still mine", "user_id": self.alice_id})
        with m.SessionLocal() as db:
            self.assertEqual(db.get(m.Topic, topic_id).user_id, self.bob_id)
        self.assertEqual(self.alice.get(f"/topic-records?user_id={self.bob_id}").json(), [])

    def test_both_users_can_check_in_same_day_independently(self):
        self.assertFalse(self.alice.get("/checkins/today").json()["checked_in"])
        self.assertTrue(self.alice.post("/checkins/today").json()["checked_in"])
        self.assertFalse(self.bob.get("/checkins/today").json()["checked_in"])
        self.assertTrue(self.bob.post("/checkins/today").json()["checked_in"])
        self.assertTrue(self.alice.post("/checkins/today").json()["checked_in"])
        with m.SessionLocal() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(m.Checkin)), 2)

    def test_legacy_indexes_are_scoped_before_indexing(self):
        alice_topic = self.create(self.alice, "Alice first")
        self.bob.post("/topics", json={"title": "Bob first"})
        self.assertEqual(self.bob.get("/topics/0").json(), "Bob first")
        self.assertEqual(self.bob.get("/topics/1").status_code, 404)
        self.assertEqual(self.bob.get("/topics?keyword=Alice").json(), [])
        self.assertEqual(self.bob.put("/topics/0", json={"title": "Bob updated"}).status_code, 200)
        self.assertEqual(self.bob.delete("/topics/0").status_code, 200)
        self.assertEqual(self.bob.get("/topics").json(), [])
        self.assertEqual(self.alice.get(f"/topic-records/{alice_topic}").json()["title"], "Alice first")

    def test_old_unowned_records_are_hidden(self):
        with m.SessionLocal() as db:
            record = m.Topic(title="legacy", status="completed")
            db.add(record)
            db.commit()
            legacy_id = record.id
        for client in (self.alice, self.bob):
            self.assertEqual(client.get("/topic-records").json(), [])
            self.assertEqual(client.get("/topics").json(), [])
            self.assertEqual(client.get("/topic-records/count").json(), 0)
            self.assertEqual(client.get("/dashboard-stats").json()["total"], 0)
            self.assertEqual(client.get(f"/topic-records/{legacy_id}").status_code, 404)

    def test_expired_invalid_and_logged_out_sessions_are_rejected(self):
        old_token = self.alice.cookies.get(m.COOKIE_NAME)
        with m.SessionLocal() as db:
            session = db.get(m.LoginSession, m.hash_token(old_token))
            session.expires_at = m.utc_now() - timedelta(seconds=1)
            db.commit()
        self.assertEqual(self.alice.get("/topic-records").status_code, 401)
        invalid = self.client()
        invalid.cookies.set(m.COOKIE_NAME, "forged-token")
        self.assertEqual(invalid.get("/topic-records").status_code, 401)
        bob_token = self.bob.cookies.get(m.COOKIE_NAME)
        self.assertEqual(self.bob.post("/auth/logout").status_code, 200)
        self.bob.cookies.set(m.COOKIE_NAME, bob_token)
        self.assertEqual(self.bob.get("/topic-records").status_code, 401)

    def test_refresh_and_switch_account_reloads_correct_data(self):
        topic_id = self.create(self.alice)
        self.assertEqual(self.alice.get("/auth/me").json()["id"], self.alice_id)
        self.assertEqual(self.alice.get(f"/topic-records/{topic_id}").status_code, 200)
        self.alice.post("/auth/logout")
        self.alice.post("/auth/login", json={"username": "bob", "password": "test-password-123"})
        self.assertEqual(self.alice.get("/auth/me").json()["id"], self.bob_id)
        self.assertEqual(self.alice.get("/topic-records").json(), [])

    def test_untrusted_or_missing_origin_cannot_modify_data(self):
        topic_id = self.create(self.alice)
        for origin in ("https://evil.example", "null"):
            response = self.alice.delete(f"/topic-records/{topic_id}", headers={"Origin": origin})
            self.assertEqual(response.status_code, 403)
        del self.alice.headers["Origin"]
        self.assertEqual(self.alice.delete(f"/topic-records/{topic_id}").status_code, 403)
        self.assertEqual(self.alice.get(f"/topic-records/{topic_id}").status_code, 200)

    def test_owned_crud_validation_and_ids(self):
        topic_id = self.create(self.alice)
        self.assertEqual(self.alice.put(f"/topic-records/{topic_id}", json={"title": "edited"}).status_code, 200)
        self.assertEqual(self.alice.patch(f"/topic-records/{topic_id}/status", json={"status": "in_progress"}).status_code, 200)
        self.assertEqual(self.alice.get("/dashboard-stats").json()["in_progress"], 1)
        self.assertEqual(self.alice.patch(f"/topic-records/{topic_id}/status", json={"status": "bad"}).status_code, 422)
        self.assertEqual(self.alice.post("/topic-records", json={"title": "  "}).status_code, 400)
        self.assertEqual(self.alice.post("/topic-records", json={}).status_code, 422)
        self.assertEqual(self.alice.delete(f"/topic-records/{topic_id}").status_code, 200)
        self.assertGreater(self.create(self.alice), topic_id)


if __name__ == "__main__":
    unittest.main()
