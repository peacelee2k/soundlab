"""v2 대체 테스트: 기존 "/" 화면(레거시)의 기능을 /v2 에서 같은 API 계약으로 쓸 수 있는지 확인한다.

기존 tests/test_ui.py, test_library_ui.py, test_integration.py 는 "/" 화면의 DOM ID에 묶여 있어
그대로 두고, 같은 기능을 v2 화면 기준으로 검증하는 파일이다.
"""
import os
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from fastapi.testclient import TestClient

_tmp = tempfile.TemporaryDirectory()
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "v2_parity.db")

from app.core.gear_mapper import GearMapper  # noqa: E402
from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402

STATIC_V2 = Path(__file__).resolve().parents[1] / "app" / "static_v2"


def _analysis(title="Parity Song", artist="Parity Artist"):
    return {"track_title": title, "artist": artist, "harmony": {}, "rhythm": {},
            "instruments": {}, "sound": {}, "production": {}, "key_sounds": []}


class ParityTest(unittest.TestCase):
    def setUp(self):
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "v2_parity.db")
        init_db()  # 다른 테스트가 경로를 바꿨을 때 빈 DB가 되지 않도록 스키마를 보장
        self.c = TestClient(app)
        # 라이브러리 API 는 로그인 세션이 필요하다 (인증 추가 이후)
        email = "parity_lib@test.co"
        self.c.post("/api/v2/auth/signup", json={"email": email, "password": "pw-parity-1234", "display_name": "parity"})
        self.c.post("/api/v2/auth/login", json={"email": email, "password": "pw-parity-1234"})
        self.mapper = GearMapper()

    def tearDown(self):
        from app.db.database import get_connection as raw
        with raw() as conn:
            conn.execute("DELETE FROM tracks WHERE artist LIKE 'Parity Artist%'")

    # 1) 피드백 튜닝: 레거시와 같은 API, 같은 4개 피드백 키
    def test_feedback_tuning_keys_work(self):
        for key in ("too_harsh", "too_muddy", "lacks_sustain", "too_dry"):
            r = self.c.post("/api/recipe/tune", json={"gear": "guitar_rig", "feedback": key})
            self.assertEqual(r.status_code, 200, key)
            body = r.json()
            self.assertEqual(body["status"], "success")
            self.assertIn("signal_chain", body["recipe"])

    def test_studio_has_feedback_buttons_for_all_keys(self):
        html = (STATIC_V2 / "studio.html").read_text(encoding="utf-8")
        for key in ("too_harsh", "too_muddy", "lacks_sustain", "too_dry"):
            self.assertIn(f'data-fb="{key}"', html, key)

    # 2) 중복 확인 후 덮어쓰기 저장
    def test_duplicate_check_and_overwrite(self):
        recipe = asdict(self.mapper.generate_fuzz_recipe("guitar_rig"))
        analysis = _analysis()
        first = self.c.post("/api/library/save", json={"analysis": analysis, "gear": "guitar_rig"})
        self.assertEqual(first.status_code, 200, first.text)
        dup = self.c.get("/api/library/check-duplicate", params={
            "title": analysis["track_title"], "artist": analysis["artist"],
            "gear": "guitar_rig", "sound_id": recipe["sound_id"],
        }).json()
        self.assertTrue(dup["exists"])
        self.assertEqual(dup["recipe_id"], first.json()["recipe_id"])

        again = self.c.post("/api/library/save", json={
            "analysis": analysis, "gear": "guitar_rig",
            "overwrite_recipe_id": dup["recipe_id"],
        })
        self.assertEqual(again.status_code, 200, again.text)
        self.assertEqual(again.json()["recipe_id"], dup["recipe_id"])

    # 3) 삭제: 사운드, 곡
    def test_delete_recipe_and_track(self):
        saved = self.c.post("/api/library/save", json={"analysis": _analysis("Parity Del", "Parity Artist D"),
                                                       "gear": "ableton"}).json()
        self.assertEqual(self.c.delete(f"/api/library/recipes/{saved['recipe_id']}").status_code, 200)
        self.assertEqual(self.c.delete(f"/api/library/{saved['track_id']}").status_code, 200)
        self.assertEqual(self.c.get(f"/api/library/{saved['track_id']}").status_code, 404)

    # 4) 엑셀 내보내기: 전체, 곡별
    def test_excel_export_all_and_per_track(self):
        saved = self.c.post("/api/library/save", json={"analysis": _analysis("Parity Xlsx", "Parity Artist X"),
                                                       "gear": "kurzweil"}).json()
        all_r = self.c.get("/api/library/export.xlsx")
        self.assertEqual(all_r.status_code, 200)
        self.assertIn("soundcraft_library.xlsx", all_r.headers["content-disposition"])
        one_r = self.c.get("/api/library/export.xlsx", params={"track_id": saved["track_id"]})
        self.assertEqual(one_r.status_code, 200)
        self.assertIn(f"soundcraft_track_{saved['track_id']}.xlsx", one_r.headers["content-disposition"])
        self.assertTrue(one_r.content.startswith(b"PK"))  # xlsx 는 zip 컨테이너

    # 5) 홈 샘플 칩 -> 검색 화면 자동 분석 파라미터
    def test_home_sample_chips_point_to_search_with_query(self):
        html = (STATIC_V2 / "index.html").read_text(encoding="utf-8")
        self.assertIn("search.html?title=Smells%20Like%20Teen%20Spirit&artist=Nirvana", html)
        search_js = (STATIC_V2 / "assets" / "search.js").read_text(encoding="utf-8")
        self.assertIn("URLSearchParams(location.search)", search_js)

    # 7) 사운드별 레시피: 목록, 지정된 사운드(ready), 값 미지정(unset), 알 수 없는 사운드(404)
    def test_sound_recipes_by_sound(self):
        sounds = self.c.get("/api/v2/sounds").json()["sounds"]
        self.assertEqual(len(sounds), 6)  # Fuzz 1 + 나머지 5
        fuzz = self.c.get("/api/v2/sound-recipe", params={"sound_id": "fuzz_chorus_guitar", "gear": "ableton"}).json()
        self.assertEqual(fuzz["status"], "ready")
        self.assertTrue(fuzz["recipe"]["signal_chain"])
        unset = self.c.get("/api/v2/sound-recipe", params={"sound_id": "muted_funk_guitar", "gear": "ableton"}).json()
        self.assertEqual(unset["status"], "unset")
        self.assertIsNone(unset["recipe"])
        self.assertEqual(self.c.get("/api/v2/sound-recipe", params={"sound_id": "nope", "gear": "ableton"}).status_code, 404)
        self.assertEqual(self.c.get("/api/v2/sound-recipe", params={"sound_id": "fuzz_chorus_guitar", "gear": "bogus"}).status_code, 400)

    # 8) 레거시 제거 후에도 v2 루트와 레거시 경로 404
    def test_legacy_removed_and_root_is_v2(self):
        root = self.c.get("/")
        self.assertEqual(root.status_code, 200)
        self.assertIn("SoundCraft", root.text)
        self.assertEqual(self.c.get("/legacy/index.html").status_code, 404)
        self.assertEqual(self.c.get("/css/style.css").status_code, 404)

    # 6) 메모/수정값 기본값 복원은 레시피 API가 기본 레시피를 항상 돌려주는지로 확인
    def test_baseline_recipe_available_for_reset(self):
        for gear in ("guitar_rig", "ableton", "kurzweil"):
            r = self.c.get("/api/recipe/fuzz", params={"gear": gear})
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.json()["recipe"]["signal_chain"])


if __name__ == "__main__":
    unittest.main()
