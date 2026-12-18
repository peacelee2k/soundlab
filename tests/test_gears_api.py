"""사용자 장비 등록 API 테스트 (4단계 2차). AI 호출 없음."""
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import gear_repo
from app.db.database import init_db
from app.main import app


def _gear(key="my_amp", evidence="estimated", note="매뉴얼 요약: Gain 0~10", url=None):
    return {
        "gear_key": key,
        "label": "My Amp",
        "vendor": "Vendor",
        "model": "Model X",
        "modules": [
            {
                "name": "Gain",
                "type_label": "Amp",
                "params": [
                    {"name": "Drive", "unit": "0~10", "min_value": 0, "max_value": 10,
                     "evidence": evidence, "evidence_note": note, "evidence_url": url},
                ],
            }
        ],
    }


class GearApiTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("SOUNDCRAFT_DB_PATH")
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(self._tmp.name) / "gears_api.db")
        init_db()
        self.alice = self._login("alice_gear@test.co")
        self.bob = self._login("bob_gear@test.co")

    def tearDown(self):
        if self._old is None:
            os.environ.pop("SOUNDCRAFT_DB_PATH", None)
        else:
            os.environ["SOUNDCRAFT_DB_PATH"] = self._old
        self._tmp.cleanup()

    def _login(self, email):
        c = TestClient(app)
        c.post("/api/v2/auth/signup", json={"email": email, "password": "pw-gear-1234", "display_name": email})
        c.post("/api/v2/auth/login", json={"email": email, "password": "pw-gear-1234"})
        return c

    def test_anonymous_rejected(self):
        self.assertEqual(TestClient(app).post("/api/gears", json=_gear()).status_code, 401)
        self.assertEqual(TestClient(app).get("/api/gears").status_code, 401)

    def test_create_estimated_gear(self):
        r = self.alice.post("/api/gears", json=_gear())
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["source"], "user_estimated")
        wl = gear_repo.to_whitelist("my_amp", owner_user_id=None)
        self.assertEqual(wl, {})  # 공용 조회에는 안 보임
        wl_alice = gear_repo.to_whitelist("my_amp", owner_user_id=self._uid(self.alice))
        self.assertEqual(wl_alice["Gain"]["params"]["Drive"]["source"], "estimated")

    def test_verified_requires_url(self):
        r = self.alice.post("/api/gears", json=_gear(key="v_amp", evidence="verified", note=None, url=None))
        self.assertEqual(r.status_code, 400)
        ok = self.alice.post("/api/gears", json=_gear(key="v_amp", evidence="verified", note=None, url="https://example.com/manual.pdf"))
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json()["source"], "user_verified")

    def test_estimated_requires_note(self):
        r = self.alice.post("/api/gears", json=_gear(key="e_amp", evidence="estimated", note="   "))
        self.assertEqual(r.status_code, 400)

    def test_bad_evidence_level_rejected(self):
        r = self.alice.post("/api/gears", json=_gear(key="x_amp", evidence="guess"))
        self.assertEqual(r.status_code, 400)

    def test_seed_key_cannot_be_used(self):
        r = self.alice.post("/api/gears", json=_gear(key="guitar_rig"))
        self.assertEqual(r.status_code, 400)

    def test_invalid_key_format(self):
        self.assertEqual(self.alice.post("/api/gears", json=_gear(key="Bad Key")).status_code, 400)
        self.assertEqual(self.alice.post("/api/gears", json=_gear(key="ab")).status_code, 400)

    def test_min_greater_than_max_rejected(self):
        g = _gear(key="mm_amp")
        g["modules"][0]["params"][0]["min_value"] = 10
        g["modules"][0]["params"][0]["max_value"] = 0
        self.assertEqual(self.alice.post("/api/gears", json=g).status_code, 400)

    def test_duplicate_key_conflict(self):
        self.assertEqual(self.alice.post("/api/gears", json=_gear()).status_code, 200)
        self.assertEqual(self.alice.post("/api/gears", json=_gear()).status_code, 409)

    def test_other_user_cannot_see_or_delete(self):
        self.alice.post("/api/gears", json=_gear())
        self.assertEqual(self.bob.get("/api/gears").json()["gears"], [])
        self.assertEqual(self.bob.delete("/api/gears/my_amp").status_code, 404)
        self.assertEqual(len(self.alice.get("/api/gears").json()["gears"]), 1)

    def test_owner_can_delete(self):
        self.alice.post("/api/gears", json=_gear())
        self.assertEqual(self.alice.delete("/api/gears/my_amp").status_code, 200)
        self.assertEqual(self.alice.get("/api/gears").json()["gears"], [])

    def test_seed_gear_not_deletable_via_api(self):
        self.assertEqual(self.alice.delete("/api/gears/guitar_rig").status_code, 404)
        self.assertIn("Jump", gear_repo.to_whitelist("guitar_rig"))

    def _uid(self, client):
        return client.get("/api/v2/auth/me").json()["user"]["id"]


if __name__ == "__main__":
    unittest.main()
