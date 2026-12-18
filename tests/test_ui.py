"""시각/인터랙션 UI 테스트 (v2 화면 기준).

이전에는 레거시 "/" 화면의 DOM을 검사했다. "/" 가 v2 화면으로 바뀌었으므로
스튜디오 체인, 장비 전환, 노브 상세, 피드백을 v2 DOM 기준으로 검사한다.
"""
import threading
import time
import unittest
import sys
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402

PORT = 8005  # 개발 서버(8000)와 충돌하지 않도록 전용 포트 사용


class TestVisualUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server_thread = threading.Thread(
            target=lambda: uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning"),
            daemon=True,
        )
        cls.server_thread.start()
        time.sleep(2)

    def test_full_visual_ui_flow(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            # 1. 페이지 로드 (/ = v2 홈)
            page.goto(f"http://127.0.0.1:{PORT}/", wait_until="networkidle")
            self.assertIn("SoundCraft", page.title())

            # 2. 스튜디오 열기: 체인 렌더링 (Guitar Rig 기본)
            page.goto(f"http://127.0.0.1:{PORT}/studio.html", wait_until="networkidle")
            page.wait_for_selector("#chain .module", timeout=10000)
            names = page.locator("#chain .module").all_inner_texts()
            self.assertGreaterEqual(len(names), 4)
            self.assertTrue(any("Skreamer" in n for n in names))
            self.assertTrue(any("Jump" in n for n in names))

            # 3. 모듈 선택 -> 노브 + 파라미터 설명
            page.locator("#chain .module").first.click()
            page.wait_for_selector("#m-params .knob-wrap", timeout=5000)
            self.assertGreaterEqual(page.locator("#m-params .knob-wrap").count(), 1)
            self.assertTrue(len(page.inner_text("#m-params")) > 10)

            # 4. 장비 전환 (Ableton) -> 체인 교체
            page.select_option("#gear", "ableton")
            page.wait_for_function(
                "document.querySelector('#chain .module') && document.querySelector('#chain').innerText.includes('Saturator')",
                timeout=10000,
            )
            ableton_names = page.locator("#chain .module").all_inner_texts()
            self.assertTrue(any("Saturator" in n for n in ableton_names))
            self.assertTrue(any("Auto Filter" in n for n in ableton_names))

            # 5. 피드백 버튼
            page.click("[data-fb='too_harsh']")
            page.wait_for_selector("#fb-notes:not([hidden])", timeout=10000)
            self.assertIn("고음", page.inner_text("#fb-notes"))

            # 6. 콘솔/페이지 오류 없음
            self.assertEqual(errors, [])

            # 7. 스크린샷
            shot = Path(__file__).resolve().parent / "ui_screenshot.png"
            page.screenshot(path=str(shot))
            self.assertTrue(shot.exists())
            browser.close()


if __name__ == "__main__":
    unittest.main()
