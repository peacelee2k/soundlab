"""AI 추천 레시피 생성 API (/api/v2/recipe/generate) 테스트. 실제 AI 호출 없이 _call_provider 를 모킹한다."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

_tmp = tempfile.TemporaryDirectory()
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "recipe_api.db")

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.core import recipe_generator  # noqa: E402

GOOD = {
    "signal_chain": [
        {"module_name": "Saturator", "parameters": [
            {"name": "Drive", "value": "12 dB", "purpose": "포화감", "tuning_tip": "조금씩"}]}
    ],
    "uncertainty": ["원곡 설정 미확인"],
    "basis": ["설명 기반 추정"],
}


class RecipeGenerateApiTest(unittest.TestCase):
    def setUp(self):
        init_db()
        self.c = TestClient(app)
        self.email = "recipe_api_user@example.com"
        r = self.c.post("/api/v2/auth/signup", json={
            "email": self.email, "password": "password123", "display_name": "tester"})
        if r.status_code == 409:
            self.c.post("/api/v2/auth/login", json={"email": self.email, "password": "password123"})

    def tearDown(self):
        self.c.post("/api/v2/auth/logout")

    def test_requires_login(self):
        self.c.post("/api/v2/auth/logout")
        r = self.c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "x"})
        self.assertEqual(r.status_code, 401)

    def test_rejects_too_long_description(self):
        r = self.c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "a" * 1001})
        self.assertEqual(r.status_code, 422)

    def test_rejects_empty_description(self):
        r = self.c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": ""})
        self.assertEqual(r.status_code, 422)

    def test_unsupported_gear_returns_error_result(self):
        r = self.c.post("/api/v2/recipe/generate", json={"gear": "nope", "description": "warm bass"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["status"], "error")
        self.assertEqual(body["error"]["code"], "gear_not_supported")

    def test_success_returns_ai_suggestion_label(self):
        with patch.object(recipe_generator, "_call_provider", return_value=json.dumps(GOOD)):
            r = self.c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "warm drive bass"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["status"], "ready")
        self.assertEqual(body["kind"], "ai_suggestion")
        self.assertIn("원곡에서 실제로 쓰인 설정이 아닙니다", body["label"])
        self.assertEqual(body["recipe"]["signal_chain"][0]["module_name"], "Saturator")

    def test_provider_failure_returns_no_recipe(self):
        def boom(*a, **k):
            raise recipe_generator.GenerationError("timeout", "timeout")
        with patch.object(recipe_generator, "_call_provider", side_effect=boom):
            r = self.c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "warm bass"})
        body = r.json()
        self.assertEqual(body["status"], "error")
        self.assertIsNone(body["recipe"])
        self.assertEqual(body["error"]["code"], "timeout")

    def test_client_cannot_inject_facts(self):
        """facts 필드를 보내도 서버는 무시하고 facts=None 으로 호출한다."""
        captured = {}

        def spy(provider, key, prompt, timeout):
            captured["prompt"] = prompt
            return json.dumps(GOOD)

        with patch.object(recipe_generator, "_call_provider", side_effect=spy):
            self.c.post("/api/v2/recipe/generate", json={
                "gear": "ableton", "description": "warm bass", "facts": ["INJECTED FACT"]})
        self.assertNotIn("INJECTED FACT", captured["prompt"])
        self.assertIn("공식 자료 없음", captured["prompt"])


if __name__ == "__main__":
    unittest.main()

class RecipeUserKeyTest(unittest.TestCase):
    """사용자 키 경로: 비로그인 허용, 제공자 선택, 키 저장 안 함. 실제 호출 없음 (_call_provider 모킹)."""

    def setUp(self):
        init_db()
        self.c = TestClient(app)
        self.c.post("/api/v2/auth/logout")

    def test_anonymous_with_user_key_allowed_and_provider_used(self):
        with patch.object(recipe_generator, "_call_provider", return_value=json.dumps(GOOD)) as cp:
            r = self.c.post("/api/v2/recipe/generate", json={
                "gear": "ableton", "description": "warm bass", "provider": "openai", "api_key": "sk-test-user-key-1234"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(cp.call_args[0][0], "openai")
        self.assertEqual(cp.call_args[0][1], "sk-test-user-key-1234")

    def test_user_key_without_provider_rejected(self):
        r = self.c.post("/api/v2/recipe/generate", json={
            "gear": "ableton", "description": "x", "api_key": "sk-test-user-key-1234"})
        self.assertEqual(r.status_code, 400)

    def test_user_key_not_stored_anywhere(self):
        key = "sk-unique-user-key-98765"
        with patch.object(recipe_generator, "_call_provider", return_value=json.dumps(GOOD)):
            self.c.post("/api/v2/recipe/generate", json={
                "gear": "ableton", "description": "x", "provider": "anthropic", "api_key": key})
        from app.db.database import get_db_path
        blob = Path(get_db_path()).read_bytes()
        self.assertNotIn(key.encode(), blob)

    def test_server_key_with_other_provider_rejected_even_if_logged_in(self):
        # 로그인 후 서버 키로 기본 제공자가 아닌 것을 고르면 400
        email = "recipe_server_prov@example.com"
        r = self.c.post("/api/v2/auth/signup", json={"email": email, "password": "password123", "display_name": "t"})
        if r.status_code == 409:
            self.c.post("/api/v2/auth/login", json={"email": email, "password": "password123"})
        other = "openai" if recipe_generator.settings.DEFAULT_PROVIDER.lower() != "openai" else "gemini"
        with patch.object(recipe_generator, "_call_provider") as cp:
            r = self.c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "x", "provider": other})
        self.assertEqual(r.status_code, 400)
        cp.assert_not_called()
        self.c.post("/api/v2/auth/logout")
