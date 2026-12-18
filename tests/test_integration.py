"""통합 E2E (v2 화면 기준): 검색 -> 분석 카드 -> 대표 사운드 -> 스튜디오 체인/노브 -> 피드백.

이전에는 레거시 "/" 화면의 DOM ID를 검사했다. "/" 가 v2 화면으로 바뀌었으므로 v2 DOM 기준으로 다시 작성했다.
검색 단계는 외부 API(MusicBrainz/Wikipedia)에 의존한다.
"""
import threading
import time
import unittest
import sys
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tempfile  # noqa: E402
import os  # noqa: E402

_tmp = tempfile.TemporaryDirectory()
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "integ.db")

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from tests._fake_search import install_fake_search  # noqa: E402

PORT = 8006  # 전용 포트
BASE = f"http://127.0.0.1:{PORT}"


class TestFullIntegrationFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.server_thread = threading.Thread(
            target=lambda: uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning"),
            daemon=True,
        )
        cls.server_thread.start()
        time.sleep(2)

    def test_search_to_studio_full_flow(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 1100})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            install_fake_search(page)  # 유료 LLM 호출 방지: 검색 응답은 고정 결과

            # 서버 키 검색은 로그인이 필요하므로 테스트 계정으로 로그인한 세션을 만든다
            page.request.post(BASE + "/api/v2/auth/signup", data='{"email":"integ@example.com","password":"pw-integ-1234","display_name":"integ"}',
                              headers={"Content-Type": "application/json"})
            page.request.post(BASE + "/api/v2/auth/login", data='{"email":"integ@example.com","password":"pw-integ-1234"}',
                              headers={"Content-Type": "application/json"})

            # 1. 루트(/) 접속 -> v2 홈
            page.goto(BASE + "/", wait_until="networkidle")
            self.assertIn("SoundCraft", page.title())
            self.assertTrue(page.locator("a.chip").count() >= 3)  # 홈 샘플 칩

            # 2. 검색 (Nirvana - Smells Like Teen Spirit)
            page.goto(BASE + "/search.html", wait_until="networkidle")
            page.fill("#s-title", "Smells Like Teen Spirit")
            page.fill("#s-artist", "Nirvana")
            page.click("#search-form button[type=submit]")
            page.wait_for_selector("#s-result h4", timeout=120000)
            self.assertIn("Smells Like Teen Spirit", page.locator("#s-result h4").first.inner_text())

            # 3. 분석 섹션 카드 (v2 sections): 자료가 있는 섹션만 나온다. 빈 칸 카드는 없어야 한다.
            dims = page.locator("#s-result .card h4").all_inner_texts()
            for word in ("화성", "리듬", "악기", "사운드"):
                self.assertTrue(any(word in d for d in dims), word)
            self.assertFalse(any(d.strip() == "" for d in dims))

            # 4. 대표 사운드와 스튜디오 연결 버튼
            sound_links = page.locator("a[href*='studio.html?sound=']")
            self.assertGreaterEqual(sound_links.count(), 1)

            # 5. 스튜디오: 체인 -> 블록 선택 -> 노브 -> 피드백
            page.goto(BASE + "/studio.html", wait_until="networkidle")
            page.wait_for_selector("#chain .module", timeout=15000)
            chain_names = page.locator("#chain .module").all_inner_texts()
            self.assertTrue(any("Skreamer" in n for n in chain_names))
            self.assertTrue(any("Jump" in n for n in chain_names))

            page.locator("#chain .module").first.click()
            page.wait_for_selector("#m-params .knob-wrap", timeout=5000)
            self.assertGreaterEqual(page.locator("#m-params .knob-wrap").count(), 1)

            page.click("[data-fb='too_harsh']")
            page.wait_for_selector("#fb-notes:not([hidden])", timeout=10000)
            self.assertIn("고음", page.inner_text("#fb-notes"))

            self.assertEqual(errors, [])

            # 6. 통합 스크린샷
            shot = Path(__file__).resolve().parent / "integration_screenshot.png"
            page.screenshot(path=str(shot), full_page=True)
            self.assertTrue(shot.exists())
            browser.close()


if __name__ == "__main__":
    unittest.main()
