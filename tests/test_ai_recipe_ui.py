"""AI 추천 시작값 패널 E2E (스튜디오 화면). 생성 API 응답은 page.route 로 모킹하여 실제 AI 를 호출하지 않는다.

별도 DB(SOUNDCRAFT_DB_PATH)와 포트 8010 을 쓰므로 실제 data/soundcraft.db 는 건드리지 않는다.
"""
import json
import os
import tempfile
import threading
import time
import unittest
import sys
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_tmp = tempfile.TemporaryDirectory()
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "ai_ui.db")

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402

PORT = 8010
BASE = f"http://127.0.0.1:{PORT}"

LABEL = "유사 사운드를 위한 추천 시작값 (원곡에서 실제로 쓰인 설정이 아닙니다)"

READY = {
    "status": "partial",
    "kind": "ai_suggestion",
    "label": LABEL,
    "gear": "ableton",
    "gear_label": "Ableton",
    "provider": "gemini",
    "recipe": {"target_gear": "Ableton", "signal_chain": [{
        "order": 1, "module_name": "Saturator", "module_type": "Distortion",
        "parameters": [{"name": "Drive", "value": "12", "unit": "dB", "source": "spec",
                        "purpose": "포화감", "tuning_tip": "조금씩"}]}]},
    "info_blocks": [],
    "rejected": [{"module_name": "Made Up FX", "param_name": "Magic", "value": "9",
                  "reason": "module_not_in_whitelist"}],
    "uncertainty": ["원곡 설정 미확인"],
    "basis": ["설명 기반 추정"],
    "error": None,
    "notice": "일부 항목(1개)은 허용 목록에 없거나 범위를 벗어나 제외되었습니다.",
}

ERROR = {
    "status": "error", "kind": "ai_suggestion", "label": LABEL, "gear": "ableton",
    "gear_label": "Ableton", "provider": "gemini", "recipe": None, "info_blocks": [],
    "rejected": [], "uncertainty": [], "basis": [],
    "error": {"code": "timeout", "message": "timeout"}, "notice": None,
}


class TestAiRecipeStudioUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning"))
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()
        time.sleep(2)

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        _tmp.cleanup()

    def _login(self, page):
        page.request.post(BASE + "/api/v2/auth/signup", data=json.dumps(
            {"email": "ai-ui@example.com", "password": "pw-1234567", "display_name": "AI UI"}),
            headers={"Content-Type": "application/json"})
        page.request.post(BASE + "/api/v2/auth/login", data=json.dumps(
            {"email": "ai-ui@example.com", "password": "pw-1234567"}),
            headers={"Content-Type": "application/json"})

    def _run(self, payload, status=200):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 1100})
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            self._login(page)

            seen = {}

            def handle(route):
                seen["body"] = route.request.post_data
                route.fulfill(status=status, content_type="application/json", body=json.dumps(payload))

            page.route("**/api/v2/recipe/generate", handle)
            page.goto(BASE + "/studio.html", wait_until="networkidle")
            page.wait_for_selector("#ai-generate")
            page.select_option("#gear", "ableton")
            page.fill("#ai-desc", "따뜻하게 찌그러진 베이스")
            page.click("#ai-generate")
            page.wait_for_selector("#ai-result .card", timeout=15000)
            result = {
                "text": page.inner_text("#ai-result"),
                "msg": page.inner_text("#ai-msg") if page.is_visible("#ai-msg") else "",
                "body": seen.get("body"),
                "errors": errors,
                "count": page.inner_text("#ai-count"),
            }
            browser.close()
            return result

    def test_ready_shows_label_rejected_and_chain(self):
        r = self._run(READY)
        self.assertIn("AI 추천 시작값", r["text"])
        self.assertIn("원곡에서 실제로 쓰인 설정이 아닙니다", r["text"])
        self.assertIn("Saturator", r["text"])
        self.assertIn("Drive", r["text"])
        self.assertIn("제외된 항목 1개", r["text"])
        self.assertIn("일부 항목(1개)", r["msg"])
        self.assertEqual(json.loads(r["body"]), {"gear": "ableton", "description": "따뜻하게 찌그러진 베이스"})
        self.assertEqual(r["errors"], [])

    def test_error_shows_reason_and_no_chain(self):
        r = self._run(ERROR)
        self.assertIn("AI 응답 시간이 초과되었습니다", r["text"])
        self.assertNotIn("Saturator", r["text"])
        self.assertIn("원곡에서 실제로 쓰인 설정이 아닙니다", r["text"])
        self.assertEqual(r["errors"], [])

    def test_empty_description_blocked_client_side(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_context().new_page()
            calls = []
            page.route("**/api/v2/recipe/generate", lambda route: (calls.append(1), route.abort()))
            page.goto(BASE + "/studio.html", wait_until="networkidle")
            page.click("#ai-generate")
            self.assertIn("설명을 입력", page.inner_text("#ai-msg"))
            self.assertEqual(calls, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
