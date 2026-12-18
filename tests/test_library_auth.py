"""라이브러리 API 인증 회귀 테스트. 비로그인 401, 로그인 후 정상, 계정 간 분리(404)."""
import os
import tempfile
import unittest
from pathlib import Path

_tmp = tempfile.TemporaryDirectory()
os.environ.setdefault("SOUNDCRAFT_DB_PATH", str(Path(_tmp.name) / "library_auth.db"))

from fastapi.testclient import TestClient  # noqa: E402

from app.db.database import get_connection, init_db  # noqa: E402
from app.main import app  # noqa: E402


class LibraryAuthTest(unittest.TestCase):
    def setUp(self):
        init_db()
        self.client = TestClient(app)
        self.email = "libauth@test.co"
        self.client.post("/api/v2/auth/signup", json={"email": self.email, "password": "pw-lib-1234", "display_name": "lib"})

    def test_anonymous_list_is_rejected(self):
        self.assertEqual(TestClient(app).get("/api/library").status_code, 401)

    def test_anonymous_save_is_rejected(self):
        r = TestClient(app).post("/api/library/save", json={"analysis": {"track_title": "x", "artist": "y"}, "gear": "ableton"})
        self.assertEqual(r.status_code, 401)

    def test_anonymous_export_is_rejected(self):
        self.assertEqual(TestClient(app).get("/api/library/export.xlsx").status_code, 401)

    def test_anonymous_delete_is_rejected(self):
        self.assertEqual(TestClient(app).delete("/api/library/1").status_code, 401)

    def test_logged_in_list_works(self):
        c = TestClient(app)
        c.post("/api/v2/auth/login", json={"email": self.email, "password": "pw-lib-1234"})
        r = c.get("/api/library")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "success")

    def test_other_account_cannot_read_or_delete(self):
        owner = TestClient(app)
        owner_email = "libauth_owner@test.co"
        owner.post("/api/v2/auth/signup", json={"email": owner_email, "password": "pw-lib-1234", "display_name": "o"})
        owner.post("/api/v2/auth/login", json={"email": owner_email, "password": "pw-lib-1234"})
        owner_id = owner.get("/api/v2/auth/me").json()["user"]["id"]
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO tracks (owner_user_id,title,artist,release_year,genre,analysis_json,memo,created_at,updated_at) "
                "VALUES (?,?,?,?,?,?,?,datetime('now'),datetime('now'))",
                (owner_id, "AuthProbe", "Probe", "2000", "x", "{}", ""))
            track_id = cur.lastrowid
        try:
            other = TestClient(app)
            other.post("/api/v2/auth/login", json={"email": self.email, "password": "pw-lib-1234"})
            self.assertEqual(other.get(f"/api/library/{track_id}").status_code, 404)
            self.assertEqual(other.delete(f"/api/library/{track_id}").status_code, 404)
            self.assertEqual(owner.get(f"/api/library/{track_id}").status_code, 200)
        finally:
            with get_connection() as conn:
                conn.execute("DELETE FROM tracks WHERE id=?", (track_id,))


if __name__ == "__main__":
    unittest.main()