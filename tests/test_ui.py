import threading
import time
import unittest
import sys
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app

class TestVisualUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 백그라운드 스레드에서 Uvicorn 서버 구동
        cls.server_thread = threading.Thread(
            target=lambda: uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning"),
            daemon=True
        )
        cls.server_thread.start()
        time.sleep(2)  # 서버 준비 대기

    def test_full_visual_ui_flow(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            
            # 1. 페이지 로드
            page.goto("http://127.0.0.1:8000/", wait_until="networkidle")
            self.assertIn("SoundCraft", page.title())

            # 2. 기본 헤더 및 안내 배지 검증
            badge_text = page.locator(".badge-diagram").first.inner_text()
            self.assertIn("설명용 인터랙티브 가이드 다이어그램", badge_text)

            # 3. 신호 체인 블록 렌더링 검증 (Guitar Rig 7)
            chain_nodes = page.locator(".chain-node").all_inner_texts()
            self.assertTrue(len(chain_nodes) >= 4)
            self.assertTrue(any("Skreamer" in n for n in chain_nodes))
            self.assertTrue(any("Jump" in n for n in chain_nodes))

            # 4. 노브 클릭 시 파라미터 인스펙터 상세 표시 검증
            # Skreamer Drive 노브 클릭
            drive_knob = page.locator(".knob-item:has-text('Drive')").first
            drive_knob.click()
            time.sleep(0.3)
            insp_name = page.locator("#insp-name").inner_text()
            self.assertIn("Drive", insp_name)
            insp_purpose = page.locator("#insp-purpose").inner_text()
            self.assertTrue(len(insp_purpose) > 10)

            # 5. 장비 탭 전환 (Ableton Live 12 Lite)
            ableton_tab = page.locator(".gear-tab-btn[data-gear='ableton']")
            ableton_tab.click()
            time.sleep(0.5)
            ableton_chain = page.locator(".chain-node").all_inner_texts()
            self.assertTrue(any("Saturator" in n for n in ableton_chain))
            self.assertTrue(any("Auto Filter" in n for n in ableton_chain))

            # 6. 피드백 버튼 동작 검증 ("소리가 너무 날카롭고 쏩니다")
            harsh_btn = page.locator(".feedback-btn[data-fb='too_harsh']")
            harsh_btn.click()
            time.sleep(0.5)
            feedback_notes = page.locator("#feedback-notes").inner_text()
            self.assertIn("고음역대 자극 완화", feedback_notes)

            # 7. 검증 스크린샷 캡처
            screenshot_path = Path(__file__).resolve().parent / "ui_screenshot.png"
            page.screenshot(path=str(screenshot_path))
            self.assertTrue(screenshot_path.exists())
            print(f"\n[UI Test] 스크린샷 정상 저장 완료: {screenshot_path}")

            browser.close()

if __name__ == "__main__":
    unittest.main()
