"""v2 백엔드 테스트: 인증 없는 가입, 세션, 권한, 임시저장/게시/취소/이력 복원.

임시 DB를 사용하므로 data/soundcraft.db는 건드리지 않는다.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

_tmp = tempfile.TemporaryDirectory()
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "v2_test.db")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.v2 import store  # noqa: E402
from app.v2.store import get_connection  # noqa: E402


class V2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        # 다른 테스트 모듈이 SOUNDCRAFT_DB_PATH를 바꿔 놓을 수 있으므로 매 테스트마다 이 파일의 임시 DB로 되돌린다.
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "v2_test.db")
        from app.db.database import init_db
        init_db()  # 경로를 되돌린 뒤 스키마 보장 (다른 테스트가 만든 빈 DB를 쓰지 않도록)

    def tearDown(self):
        # 이 파일이 저장한 라이브러리 데이터는 테스트 뒤 지운다 (다른 테스트의 목록 개수를 바꾸지 않도록).
        from app.db.database import get_connection as raw
        with raw() as conn:
            conn.execute("DELETE FROM tracks WHERE artist LIKE 'V2 Artist%'")

    def _signup(self, email, name="테스터"):
        c = TestClient(app)
        r = c.post("/api/v2/auth/signup", json={"email": email, "password": "pw123456", "display_name": name})
        self.assertEqual(r.status_code, 200, r.text)
        return c

    def _make_admin(self, email):
        with get_connection() as conn:
            conn.execute("UPDATE v2_users SET is_admin = 1 WHERE email = ?", (email,))

    def test_signup_without_verification_and_me(self):
        c = self._signup("plain1@test.co")
        me = c.get("/api/v2/auth/me").json()["user"]
        self.assertEqual(me["email"], "plain1@test.co")
        self.assertFalse(me["is_admin"])

    def test_duplicate_email_rejected(self):
        self._signup("dup@test.co")
        r = TestClient(app).post("/api/v2/auth/signup", json={"email": "dup@test.co", "password": "pw123456", "display_name": "x"})
        self.assertEqual(r.status_code, 409)

    def test_login_wrong_password(self):
        self._signup("login1@test.co")
        r = TestClient(app).post("/api/v2/auth/login", json={"email": "login1@test.co", "password": "wrong-pw"})
        self.assertEqual(r.status_code, 401)

    def test_login_ok_and_logout(self):
        c = TestClient(app)
        c.post("/api/v2/auth/signup", json={"email": "login2@test.co", "password": "pw123456", "display_name": "y"})
        c.post("/api/v2/auth/logout")
        self.assertIsNone(c.get("/api/v2/auth/me").json()["user"])
        r = c.post("/api/v2/auth/login", json={"email": "login2@test.co", "password": "pw123456"})
        self.assertEqual(r.status_code, 200)
        self.assertIsNotNone(c.get("/api/v2/auth/me").json()["user"])

    def test_signup_password_equals_id_rejected(self):
        r = TestClient(app).post("/api/v2/auth/signup", json={"email": "samepw12@test.co", "password": "samepw12", "display_name": "z"})
        self.assertEqual(r.status_code, 400)

    def test_non_admin_cannot_edit_site(self):
        c = self._signup("user_edit@test.co")
        self.assertEqual(c.put("/api/v2/site/draft", json={"config": {}}).status_code, 403)
        self.assertEqual(c.post("/api/v2/site/publish").status_code, 403)
        self.assertEqual(TestClient(app).get("/api/v2/site?preview=1").status_code, 401)

    def test_draft_publish_discard_history_restore(self):
        email = "admin_flow@test.co"
        c = self._signup(email, "관리자")
        self._make_admin(email)
        c.post("/api/v2/auth/login", json={"email": email, "password": "pw123456"})

        base = store.get_site("published")
        cfg = c.get("/api/v2/site?preview=1").json()["config"]
        cfg["theme"]["accent"] = "#123456"
        self.assertEqual(c.put("/api/v2/site/draft", json={"config": cfg}).status_code, 200)

        # 게시 전: 공개 설정은 그대로여야 한다
        self.assertEqual(TestClient(app).get("/api/v2/site").json()["config"]["theme"]["accent"], base["theme"]["accent"])

        # 게시 -> 공개 반영
        self.assertEqual(c.post("/api/v2/site/publish").json()["config"]["theme"]["accent"], "#123456")
        self.assertEqual(TestClient(app).get("/api/v2/site").json()["config"]["theme"]["accent"], "#123456")

        # 이력에 게시 전 스냅샷이 남는다
        items = c.get("/api/v2/site/history").json()["items"]
        self.assertTrue(items)
        hid = items[0]["id"]

        # 이력 복원은 draft로만 들어간다 (공개 설정은 유지)
        restored = c.post(f"/api/v2/site/history/{hid}/restore").json()
        self.assertEqual(restored["which"], "draft")
        self.assertEqual(restored["config"]["theme"]["accent"], base["theme"]["accent"])
        self.assertEqual(TestClient(app).get("/api/v2/site").json()["config"]["theme"]["accent"], "#123456")

        # 취소: draft를 게시본으로 되돌린다
        c.put("/api/v2/site/draft", json={"config": restored["config"]})
        discarded = c.post("/api/v2/site/discard").json()
        self.assertEqual(discarded["config"]["theme"]["accent"], "#123456")

    def test_history_restore_unknown_id(self):
        email = "admin_404@test.co"
        c = self._signup(email, "관리자2")
        self._make_admin(email)
        c.post("/api/v2/auth/login", json={"email": email, "password": "pw123456"})
        self.assertEqual(c.post("/api/v2/site/history/999999/restore").status_code, 404)

    def test_v2_static_and_legacy_root_unaffected(self):
        self.assertEqual(TestClient(app).get("/v2/").status_code, 200)
        self.assertEqual(TestClient(app).get("/v2/auth.html").status_code, 200)
        self.assertEqual(TestClient(app).get("/v2/search.html").status_code, 200)
        self.assertEqual(TestClient(app).get("/v2/studio.html").status_code, 200)
        self.assertEqual(TestClient(app).get("/v2/library.html").status_code, 200)
        self.assertEqual(TestClient(app).get("/").status_code, 200)

    def test_editable_text_keys_have_defaults(self):
        """화면의 data-edit="texts.*" 키는 모두 기본 설정에 있어야 편집 패널에서 값을 읽을 수 있다."""
        import re
        keys = set()
        for name in ["index.html", "search.html", "studio.html", "library.html"]:
            html = (ROOT / "app" / "static_v2" / name).read_text(encoding="utf-8")
            keys.update(k[len("texts."):] for k in re.findall(r'data-edit="(texts\.[^"]+)"', html))
        missing = sorted(k for k in keys if k not in store.DEFAULT_CONFIG["texts"])
        self.assertEqual(missing, [], f"기본값이 없는 편집 키: {missing}")

    def test_library_api_used_by_v2_pages(self):
        """라이브러리 화면이 쓰는 기존 API(목록, 상세, 레시피 메모 수정)가 응답 구조를 유지하는지 확인."""
        c = TestClient(app)
        c.post("/api/v2/auth/signup", json={"email": "v2lib@test.co", "password": "pw-v2lib-1234", "display_name": "v2lib"})
        c.post("/api/v2/auth/login", json={"email": "v2lib@test.co", "password": "pw-v2lib-1234"})
        from app.core.gear_mapper import GearMapper
        from dataclasses import asdict
        analysis = {"track_title": "V2 Test Song", "artist": "V2 Artist", "harmony": {}, "rhythm": {},
                    "instruments": {}, "sound": {}, "production": {}, "key_sounds": []}
        recipe = asdict(GearMapper().generate_fuzz_recipe("guitar_rig"))
        first = recipe["signal_chain"][0]["parameters"][0]
        r = c.post("/api/library/save", json={
            "analysis": analysis, "gear": "guitar_rig", "recipe_memo": "테스트 메모",
            "overrides": [{"module_order": recipe["signal_chain"][0]["order"], "param_name": first["name"], "user_value": "ZZ_TEST"}],
        })
        self.assertEqual(r.status_code, 200, r.text)
        track_id = r.json()["track_id"]
        recipe_id = r.json()["recipe_id"]

        listing = c.get("/api/library").json()["tracks"]
        self.assertTrue(any(t["id"] == track_id for t in listing))

        detail = c.get(f"/api/library/{track_id}").json()["track"]
        self.assertEqual(detail["recipes"][0]["id"], recipe_id)
        self.assertEqual(detail["recipes"][0]["overrides"][0]["user_value"], "ZZ_TEST")

        r = c.put(f"/api/library/recipes/{recipe_id}", json={
            "memo": "수정 메모",
            "overrides": [{"module_order": recipe["signal_chain"][0]["order"], "param_name": first["name"], "user_value": "ZZ_TEST"}],
        })
        self.assertEqual(r.status_code, 200, r.text)
        detail = c.get(f"/api/library/{track_id}").json()["track"]
        self.assertEqual(detail["recipes"][0]["memo"], "수정 메모")
        self.assertEqual(len(detail["recipes"][0]["overrides"]), 1)

    def test_recipe_ranges_by_gear(self):
        c = TestClient(app)
        for gear in ("guitar_rig", "ableton", "kurzweil"):
            r = c.get("/api/v2/recipe-ranges", params={"gear": gear})
            self.assertEqual(r.status_code, 200)
            for p in r.json()["params"]:
                if p["numeric"]:
                    rg = p["range"]
                    base = float(str(p["value"]).replace("+", ""))
                    self.assertLessEqual(rg["min"], base)
                    self.assertGreaterEqual(rg["max"], base)
                    self.assertIn(rg["source"], ("spec", "spec+widened", "estimated"))
        self.assertEqual(c.get("/api/v2/recipe-ranges", params={"gear": "bogus"}).status_code, 400)

    def test_analysis_saved_per_user(self):
        c = TestClient(app)
        email = "analysis_owner@example.com"
        c.post("/api/v2/auth/signup", json={"email": email, "password": "pw-1234567", "display_name": "A"})
        c.post("/api/v2/auth/login", json={"email": email, "password": "pw-1234567"})
        self.assertIsNone(c.get("/api/v2/analysis").json()["analysis"])
        data = {"track_title": "Saved Song", "artist": "Saved Artist"}
        self.assertEqual(c.put("/api/v2/analysis", json={"analysis": data}).status_code, 200)
        self.assertEqual(c.get("/api/v2/analysis").json()["analysis"]["track_title"], "Saved Song")
        # 비로그인은 401
        self.assertEqual(TestClient(app).get("/api/v2/analysis").status_code, 401)

    def test_recipe_and_search_api_still_available(self):
        r = TestClient(app).get("/api/recipe/fuzz?gear=guitar_rig")
        self.assertEqual(r.status_code, 200)
        self.assertGreaterEqual(len(r.json()["recipe"]["signal_chain"]), 1)
        # 검색 API는 입력 검증만 확인 (외부 자료 조회 없이 400)
        r = TestClient(app).post("/api/search", json={"title": " ", "artist": "x"})
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()
