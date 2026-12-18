"""라이브러리 E2E (v2 화면 기준): 검색 -> 스튜디오 노브 수정 -> 메모 -> 저장 -> 라이브러리 목록/상세 -> 곡 메모 -> 엑셀.

임시 DB(SOUNDCRAFT_DB_PATH)와 별도 포트(8002)를 사용하므로 실제 data/soundcraft.db는 건드리지 않는다.
검색 단계는 외부 API(MusicBrainz/Wikipedia)에 의존한다.
"""
import io
import os
import tempfile
import threading
import time
import unittest
import sys
from pathlib import Path

import uvicorn
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_tmp = tempfile.TemporaryDirectory()
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "e2e.db")

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from tests._fake_search import install_fake_search  # noqa: E402

PORT = 8002
BASE = f"http://127.0.0.1:{PORT}"
SHOT_DIR = Path(__file__).resolve().parent


class TestLibraryUIFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.server_thread = threading.Thread(
            target=lambda: uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning"),
            daemon=True,
        )
        cls.server_thread.start()
        time.sleep(2)

    @classmethod
    def tearDownClass(cls):
        _tmp.cleanup()

    def test_save_edit_list_memo_export(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 1100}, accept_downloads=True)
            page = ctx.new_page()
            page.on("dialog", lambda d: d.accept())
            install_fake_search(page)  # 유료 LLM 호출 방지: 검색 응답은 고정 결과

            # 0. 가입/로그인 (분석 결과 서버 저장과 라이브러리 저장에 세션이 필요)
            page.request.post(BASE + "/api/v2/auth/signup", data='{"email":"e2e@example.com","password":"pw-1234567","display_name":"E2E"}',
                              headers={"Content-Type": "application/json"})
            page.request.post(BASE + "/api/v2/auth/login", data='{"email":"e2e@example.com","password":"pw-1234567"}',
                              headers={"Content-Type": "application/json"})

            # 1. 검색 -> 분석 결과
            page.goto(BASE + "/search.html", wait_until="networkidle")
            page.fill("#s-title", "Smells Like Teen Spirit")
            page.fill("#s-artist", "Nirvana")
            page.click("#search-form button[type=submit]")
            page.wait_for_selector("#s-result h4", timeout=120000)

            # 2. 스튜디오: 노브 방향키 조정 -> 메모 -> 저장
            page.goto(BASE + "/studio.html", wait_until="networkidle")
            page.wait_for_selector("#chain .module", timeout=15000)
            skreamer = page.locator("#chain .module").filter(has_text="Skreamer").first
            skreamer.click()
            page.wait_for_selector("#m-params .knob-wrap", timeout=5000)
            knob = page.locator("#m-params .knob-wrap [role='slider']").first
            knob.focus()
            page.keyboard.press("ArrowUp")
            page.keyboard.press("ArrowUp")
            # 수정값 개수 표시가 1개 이상이어야 한다 (문구: "수정한 값 N개")
            import re
            count_text = page.inner_text("#save-bar [data-count]")
            m = re.search(r"(\d+)개", count_text)
            self.assertIsNotNone(m, count_text)
            self.assertGreaterEqual(int(m.group(1)), 1)

            page.fill("#sound-memo", "E2E 합주용 세팅")
            page.click("#save-bar button.primary")
            page.wait_for_function("document.getElementById('g-msg').innerText.includes('저장했습니다')", timeout=20000)
            self.assertIn("수정값", page.inner_text("#g-msg"))

            # 3. 라이브러리: 목록 -> 상세 -> 수정값 표시
            page.goto(BASE + "/library.html", wait_until="networkidle")
            page.wait_for_selector("#track-list li", timeout=10000)
            self.assertEqual(page.locator("#track-list li").count(), 1)
            with page.expect_response(lambda r: "/api/library/" in r.url and r.request.method == "GET" and r.url.rstrip("/").split("/")[-1].isdigit()):
                page.locator("#track-list li").first.click()
            page.wait_for_selector("#detail .sound-block", timeout=10000)
            time.sleep(0.5)
            self.assertIn("수정", page.inner_text("#detail"))
            # 사운드 메모는 id="memo-<recipe_id>" (곡 메모 #track-memo 와 구분)
            self.assertIn("E2E 합주용 세팅", page.input_value("[data-recipe] textarea.memo-edit"))

            # 4. 사운드 메모 수정 저장
            page.fill("[data-recipe] textarea.memo-edit", "수정된 사운드 메모")
            page.click("[data-save-memo]")
            page.wait_for_function("document.querySelector('[data-memo-status]').innerText.includes('저장했습니다')", timeout=10000)

            # 5. 곡 메모 수정 저장
            page.fill("#track-memo", "UI 테스트 곡 메모")
            page.click("#track-memo-save")
            page.wait_for_function("document.getElementById('track-memo-status').innerText.includes('저장했습니다')", timeout=10000)

            page.reload(wait_until="networkidle")
            page.wait_for_selector("#track-list li", timeout=10000)
            page.locator("#track-list li").first.click()
            page.wait_for_selector("#track-memo", timeout=10000)
            self.assertEqual(page.input_value("#track-memo"), "UI 테스트 곡 메모")

            # 6. 스크린샷
            shot = SHOT_DIR / "library_ui_screenshot.png"
            page.screenshot(path=str(shot))
            self.assertTrue(shot.exists())

            # 7. 엑셀 다운로드 (전체) -> 3시트 + 수정값 포함
            with page.expect_download() as dl_info:
                page.click("#export-all")
            data = Path(dl_info.value.path()).read_bytes()
            wb = load_workbook(io.BytesIO(data))
            self.assertEqual(len(wb.sheetnames), 3)
            ws = wb.worksheets[2]  # 3번째 시트: 사운드 레시피
            header = [c.value for c in ws[1]]
            changed_col = header.index("수정 여부")  # 헤더 정확 일치 (app/core/excel_exporter.py _sheet_recipes)
            rows = list(ws.iter_rows(min_row=2, values_only=True))
            self.assertTrue(any(r[changed_col] == "수정됨" for r in rows if r and r[changed_col]))

            browser.close()


if __name__ == "__main__":
    unittest.main()
