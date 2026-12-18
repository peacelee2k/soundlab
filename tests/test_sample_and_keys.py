"""예시 화면(sample.html)과 사용자 키 경로 점검. 외부 호출 없음."""
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

STATIC = Path(__file__).resolve().parent.parent / "app" / "static_v2"


class SampleAndKeysTest(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(app)

    def test_sample_page_and_data_served_without_login(self):
        self.assertEqual(self.c.get("/sample.html").status_code, 200)
        r = self.c.get("/assets/sample_analysis.json")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertIn("예시 데이터", d["_notice"])
        self.assertIn("(예시)", d["sections"][0]["items"][0]["content"])

    def test_sample_data_marked_as_example_everywhere(self):
        # 예시 파일의 모든 제공자 표기는 예시임을 드러내야 한다 (실제 AI 응답으로 오인 방지)
        d = self.c.get("/assets/sample_analysis.json").json()
        self.assertIn("예시", d["analyzer_provider"])

    def test_sample_page_has_no_ai_call_code(self):
        js = (STATIC / "assets" / "sample.js").read_text(encoding="utf-8")
        self.assertNotIn("/api/", js)

    def test_menus_link_to_sample_page(self):
        for name in ("index.html", "search.html", "studio.html", "library.html", "gears.html"):
            self.assertIn("sample.html", (STATIC / name).read_text(encoding="utf-8"), name)

    def test_recipe_generate_anonymous_without_key_is_401(self):
        self.c.post("/api/v2/auth/logout")
        r = self.c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "x"})
        self.assertEqual(r.status_code, 401)

    def test_gear_research_anonymous_is_401(self):
        self.c.post("/api/v2/auth/logout")
        r = TestClient(app).post("/api/gears/research", json={"name": "Serum", "provider": "openai", "api_key": "sk-test-1234567"})
        self.assertEqual(r.status_code, 401)


if __name__ == "__main__":
    unittest.main()