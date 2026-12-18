"""라이브러리 API 인증 테스트: 비로그인 접근은 401, 로그인 후에는 기존 동작 유지."""
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


class LibraryAuthTest(unittest.TestCase):
    def setUp(self):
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


if __name__ == "__main__":
    unittest.main()