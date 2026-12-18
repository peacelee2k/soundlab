"""AI 장비 조사 테스트 (4단계 3차). LLM 호출은 전부 mock 이므로 유료 호출이 없다."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app.core.gear_research import normalize_research
from app.core.recipe_generator import GenerationError
from app.db import gear_repo
from app.db.database import get_connection, init_db
from app.main import app

_GOOD = {
    "vendor": "Acme",
    "model": "Amp X",
    "version": "1.0",
    "kind": "plugin",
    "modules": [
        {
            "name": "Gain",
            "type_label": "Amp",
            "params": [
                {"name": "Drive", "unit": "0~10", "min_value": 0, "max_value": 10,
                 "enum": None, "evidence_url": "https://acme.example/manual.pdf", "evidence_note": "p.3 Drive 0-10"},
                {"name": "Bright", "unit": "switch", "enum": ["On", "Off"],
                 "evidence_url": "", "evidence_note": "매뉴얼 설명: Bright 스위치"},
                {"name": "Mystery", "unit": "", "evidence_url": "", "evidence_note": ""},
            ],
        }
    ],
}


class NormalizeTest(unittest.TestCase):
    def test_verified_requires_url_and_unsourced_becomes_estimated(self):
        draft, notes = normalize_research(_GOOD)
        params = {p["name"]: p for p in draft["modules"][0]["params"]}
        self.assertEqual(params["Drive"]["evidence"], "verified")
        self.assertEqual(params["Bright"]["evidence"], "estimated")
        self.assertIsNone(params["Bright"]["evidence_url"])

    def test_param_without_any_evidence_is_dropped(self):
        draft, notes = normalize_research(_GOOD)
        names = [p["name"] for p in draft["modules"][0]["params"]]
        self.assertNotIn("Mystery", names)
        self.assertTrue(any("Mystery" in n for n in notes))

    def test_bad_url_is_not_verified(self):
        raw = {"modules": [{"name": "M", "params": [
            {"name": "P", "unit": "", "evidence_url": "ftp://x", "evidence_note": "근거 문장"}]}]}
        draft, notes = normalize_research(raw)
        self.assertEqual(draft["modules"][0]["params"][0]["evidence"], "estimated")
        self.assertTrue(any("URL" in n for n in notes))

    def test_unknown_kind_defaults_to_plugin(self):
        draft, _ = normalize_research({"kind": "spaceship", "modules": []})
        self.assertEqual(draft["kind"], "plugin")

    def test_no_modules_adds_note(self):
        draft, notes = normalize_research({"modules": []})
        self.assertEqual(draft["modules"], [])
        self.assertTrue(notes)

    def test_normalized_draft_is_accepted_by_save_validation(self):
        """초안이 /api/gears 저장 규칙을 통과해야 한다 (verified 는 URL, estimated 는 근거 문장)."""
        from app.api.gears import GearIn, _validate
        draft, _ = normalize_research(_GOOD)
        draft["gear_key"] = "acme_amp"
        draft["label"] = "Acme Amp X"
        _validate(GearIn(**draft))  # 예외가 나면 실패


class ResearchApiTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("SOUNDCRAFT_DB_PATH")
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(self._tmp.name) / "research.db")
        init_db()
        self.client = TestClient(app)
        self.client.post("/api/v2/auth/signup", json={"email": "res@test.co", "password": "pw-res-1234", "display_name": "r"})
        self.client.post("/api/v2/auth/login", json={"email": "res@test.co", "password": "pw-res-1234"})

    def tearDown(self):
        if self._old is None:
            os.environ.pop("SOUNDCRAFT_DB_PATH", None)
        else:
            os.environ["SOUNDCRAFT_DB_PATH"] = self._old
        self._tmp.cleanup()

    def _count_user_gears(self):
        with get_connection() as conn:
            return conn.execute("SELECT COUNT(*) FROM gear_profiles WHERE owner_user_id IS NOT NULL").fetchone()[0]

    def test_anonymous_rejected(self):
        r = TestClient(app).post("/api/gears/research", json={"name": "Acme Amp", "api_key": "abcdefgh1234"})
        self.assertEqual(r.status_code, 401)

    def test_returns_draft_and_does_not_save(self):
        before = self._count_user_gears()
        with mock.patch("app.api.gears.research_gear") as rg:
            rg.return_value = {"draft": normalize_research(_GOOD)[0], "notes": [], "provider": "pickle"}
            r = self.client.post("/api/gears/research", json={"name": "Acme Amp X", "api_key": "abcdefgh1234", "provider": "pickle"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("draft", r.json())
        self.assertEqual(self._count_user_gears(), before)  # 저장되지 않음

    def test_user_key_is_passed_through_not_stored(self):
        with mock.patch("app.api.gears.research_gear") as rg:
            rg.return_value = {"draft": {"modules": []}, "notes": [], "provider": "pickle"}
            self.client.post("/api/gears/research", json={"name": "Acme Amp X", "api_key": "abcdefgh1234", "provider": "pickle"})
        args = rg.call_args[0]
        self.assertEqual(args[1], "pickle")
        self.assertEqual(args[2], "abcdefgh1234")
        with get_connection() as conn:
            tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            for t in tables:
                cols = [c[1] for c in conn.execute(f"PRAGMA table_info({t})")]
                for c in cols:
                    if "key" in c.lower() and "gear_key" != c:
                        self.fail(f"키를 저장할 수 있는 컬럼이 있음: {t}.{c}")

    def test_invalid_user_key_format_rejected(self):
        r = self.client.post("/api/gears/research", json={"name": "Acme Amp", "api_key": "bad key", "provider": "pickle"})
        self.assertEqual(r.status_code, 400)

    def test_unsupported_provider_rejected(self):
        r = self.client.post("/api/gears/research", json={"name": "Acme Amp", "api_key": "abcdefgh1234", "provider": "nope"})
        self.assertEqual(r.status_code, 400)

    def test_all_providers_allowed_with_user_key(self):
        """사용자 키가 있으면 모든 제공자를 쓸 수 있다. 키는 요청에만 쓰인다."""
        with mock.patch("app.api.gears.research_gear") as rg:
            rg.return_value = {"draft": {"modules": []}, "notes": [], "provider": "x"}
            for prov in ("openai", "gemini", "anthropic", "pickle"):
                r = self.client.post("/api/gears/research", json={"name": "Acme Amp", "api_key": "abcdefgh1234", "provider": prov})
                self.assertEqual(r.status_code, 200, prov)
        self.assertEqual([c[0][1] for c in rg.call_args_list], ["openai", "gemini", "anthropic", "pickle"])

    def test_server_key_only_for_pickle(self):
        """서버 키는 피클만 있으므로 다른 제공자를 키 없이 고르면 400."""
        with mock.patch("app.api.gears.research_gear") as rg:
            for prov in ("openai", "gemini", "anthropic"):
                r = self.client.post("/api/gears/research", json={"name": "Acme Amp", "provider": prov})
                self.assertEqual(r.status_code, 400, prov)
        rg.assert_not_called()

    def test_server_key_path_always_uses_pickle(self):
        with mock.patch("app.api.gears.research_gear") as rg, \
             mock.patch("app.api.gears.settings") as s:
            s.PICKLE_API_KEY = "pickle-test-key-123"
            rg.return_value = {"draft": {"modules": []}, "notes": [], "provider": "pickle"}
            self.client.post("/api/gears/research", json={"name": "Acme Amp"})
        self.assertEqual(rg.call_args[0][1], "pickle")
        self.assertEqual(rg.call_args[0][2], "pickle-test-key-123")

    def test_missing_server_key_gives_503(self):
        with mock.patch("app.api.gears.settings") as s:
            s.PICKLE_API_KEY = None
            r = self.client.post("/api/gears/research", json={"name": "Acme Amp"})
        self.assertEqual(r.status_code, 503)

    def test_generation_timeout_maps_to_504(self):
        with mock.patch("app.api.gears.research_gear", side_effect=GenerationError("timeout", "느림")):
            r = self.client.post("/api/gears/research", json={"name": "Acme Amp", "api_key": "abcdefgh1234", "provider": "pickle"})
        self.assertEqual(r.status_code, 504)

    def test_other_generation_error_maps_to_502(self):
        with mock.patch("app.api.gears.research_gear", side_effect=GenerationError("bad_response", "형식 오류")):
            r = self.client.post("/api/gears/research", json={"name": "Acme Amp", "api_key": "abcdefgh1234", "provider": "pickle"})
        self.assertEqual(r.status_code, 502)

    def test_draft_can_be_saved_after_confirmation(self):
        """확인 후 저장: 초안을 /api/gears 에 넣으면 저장된다."""
        draft = normalize_research(_GOOD)[0]
        payload = {"gear_key": "acme_amp", "label": "Acme Amp X", **{k: draft[k] for k in ("vendor", "model", "version", "kind", "modules")}}
        r = self.client.post("/api/gears", json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("Gain", gear_repo.to_whitelist("acme_amp", owner_user_id=self._uid()))

    def _uid(self):
        return self.client.get("/api/v2/auth/me").json()["user"]["id"]


if __name__ == "__main__":
    unittest.main()
