"""서버 키 AI 일일 한도 테스트. 실제 AI 호출은 모킹. 임시 DB 사용."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_tmp = tempfile.TemporaryDirectory()
os.environ.setdefault("SOUNDCRAFT_DB_PATH", str(Path(_tmp.name) / "daily_limit.db"))

from fastapi.testclient import TestClient  # noqa: E402

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.v2 import store  # noqa: E402


class DailyLimitStoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def _user(self, email):
        c = TestClient(app)
        c.post("/api/v2/auth/signup", json={"email": email, "password": "limit-pass-1234", "display_name": "l"})
        c.post("/api/v2/auth/login", json={"email": email, "password": "limit-pass-1234"})
        return c, c.get("/api/v2/auth/me").json()["user"]["id"]

    def test_counts_up_to_limit_then_raises(self):
        _, uid = self._user("limit_store@example.com")
        with patch.object(store, "SERVER_AI_DAILY_LIMIT", 2):
            store.consume_server_ai(uid, "analysis")
            store.consume_server_ai(uid, "analysis")
            with self.assertRaises(store.DailyLimitExceeded):
                store.consume_server_ai(uid, "analysis")

    def test_kinds_are_counted_separately(self):
        _, uid = self._user("limit_kind@example.com")
        with patch.object(store, "SERVER_AI_DAILY_LIMIT", 1):
            store.consume_server_ai(uid, "analysis")
            store.consume_server_ai(uid, "recipe")  # 다른 종류는 별도 한도

    def test_recipe_endpoint_returns_429_after_limit(self):
        c, _ = self._user("limit_recipe@example.com")
        ok = {"status": "ready", "gear": "ableton", "provider": "gemini", "chain": [], "rejected": []}
        with patch.object(store, "SERVER_AI_DAILY_LIMIT", 1), \
             patch("app.core.recipe_generator.RecipeGenerator.generate") as gen:
            gen.return_value = type("R", (), {"to_dict": lambda self: ok})()
            first = c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "warm"})
            second = c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "warm"})
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 429)
        self.assertIn("한도", second.json()["detail"])

    def test_user_key_does_not_consume_server_quota(self):
        c, uid = self._user("limit_userkey@example.com")
        ok = {"status": "ready", "gear": "ableton", "provider": "openai", "chain": [], "rejected": []}
        with patch.object(store, "SERVER_AI_DAILY_LIMIT", 0), \
             patch("app.core.recipe_generator.RecipeGenerator.generate") as gen:
            gen.return_value = type("R", (), {"to_dict": lambda self: ok})()
            r = c.post("/api/v2/recipe/generate", json={
                "gear": "ableton", "description": "warm", "provider": "openai", "api_key": "sk-user-key-123456"})
        self.assertEqual(r.status_code, 200, r.text)


if __name__ == "__main__":
    unittest.main()