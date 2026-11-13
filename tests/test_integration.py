import threading
import time
import unittest
import sys
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app

class TestFullIntegrationFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Uvicorn 서버를 백그라운드 스레드로 구동
        cls.server_thread = threading.Thread(
            target=lambda: uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning"),
            daemon=True
        )
        cls.server_thread.start()
        time.sleep(2)

    def test_search_to_recipe_full_flow(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 1100})

            # 1. 메인 웹앱 접속
            page.goto("http://127.0.0.1:8001/", wait_until="networkidle")
            self.assertIn("SoundCraft", page.title())

            # 2. 곡 검색 실행 (Nirvana - Smells Like Teen Spirit)
            page.fill("#search-title", "Smells Like Teen Spirit")
            page.fill("#search-artist", "Nirvana")
            page.click("#search-btn")

            # 3. 분석 결과 카드 렌더링 대기
            page.wait_for_selector("#overview-card", state="visible", timeout=15000)
            ov_title = page.locator("#ov-title").inner_text()
            self.assertIn("Smells Like Teen Spirit", ov_title)

            # 4. 5대 다차원 분석 카드 렌더링 확인
            page.wait_for_selector("#analysis-section", state="visible")
            dim_cards = page.locator(".dim-card").all_inner_texts()
            self.assertEqual(len(dim_cards), 5)
            self.assertTrue(any("화성" in c for c in dim_cards))
            self.assertTrue(any("리듬" in c for c in dim_cards))
            self.assertTrue(any("프로덕션" in c for c in dim_cards))

            # 5. 대표 사운드 목록 확인 및 [내 장비로 사운드 구현하기] 클릭
            page.wait_for_selector("#key-sounds-section", state="visible")
            sound_cards = page.locator(".sound-card").all_inner_texts()
            self.assertTrue(len(sound_cards) >= 1)
            self.assertTrue(any("퍼즈" in s for s in sound_cards))

            recipe_btn = page.locator(".sound-card-btn").first
            recipe_btn.click()

            # 6. 사운드 구현 랙 열림 및 노브 렌더링 확인
            page.wait_for_selector("#recipe-section", state="visible")
            chain_nodes = page.locator("#chain-flow .chain-node").all_inner_texts()
            self.assertTrue(len(chain_nodes) >= 4)

            # 7. 노브 클릭하여 인스펙터 상세 표시 확인
            skreamer_drive = page.locator(".knob-item:has-text('Drive')").first
            skreamer_drive.click()
            time.sleep(0.3)
            insp_name = page.locator("#insp-name").inner_text()
            self.assertIn("Drive", insp_name)

            # 8. 피드백 버튼 ("소리가 너무 날카롭고 쏩니다") 클릭 및 보정 확인
            harsh_btn = page.locator(".feedback-btn[data-fb='too_harsh']")
            harsh_btn.click()
            time.sleep(0.5)
            feedback_notes = page.locator("#feedback-notes").inner_text()
            self.assertIn("고음역대 자극 완화", feedback_notes)

            # 9. 통합 검증 스크린샷 저장
            screenshot_path = Path(__file__).resolve().parent / "integration_screenshot.png"
            page.screenshot(path=str(screenshot_path), full_page=True)
            self.assertTrue(screenshot_path.exists())
            print(f"\n[Integration Test] 통합 스크린샷 저장 완료: {screenshot_path}")

            browser.close()

if __name__ == "__main__":
    unittest.main()
