"""장비 등록 저장소 테스트 (계획 문서 5장, 4단계 1차).

- 기존 WHITELIST 3종이 DB 시드로 이관되고, to_whitelist() 가 같은 구조를 돌려준다.
- 시드는 여러 번 init_db 해도 중복되지 않는다.
- 사용자 장비는 소유자에게만 보이고, 같은 키면 소유자 것이 우선한다.
"""
import os
import tempfile
import unittest
from pathlib import Path

from app.core.gear_whitelist import WHITELIST, GEAR_LABELS, GEARS
from app.db import gear_repo
from app.db.database import get_connection, init_db


class GearRepoTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("SOUNDCRAFT_DB_PATH")
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(self._tmp.name) / "gear.db")
        init_db()

    def tearDown(self):
        if self._old is None:
            os.environ.pop("SOUNDCRAFT_DB_PATH", None)
        else:
            os.environ["SOUNDCRAFT_DB_PATH"] = self._old
        self._tmp.cleanup()

    def test_seed_has_three_public_gears(self):
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT gear_key, source FROM gear_profiles WHERE owner_user_id IS NULL ORDER BY gear_key"
            ).fetchall()
        self.assertEqual([r["gear_key"] for r in rows], sorted(GEARS))
        self.assertTrue(all(r["source"] == "seed_verified" for r in rows))

    def test_seed_is_idempotent(self):
        init_db()
        init_db()
        with get_connection() as conn:
            n = conn.execute("SELECT COUNT(*) FROM gear_profiles WHERE owner_user_id IS NULL").fetchone()[0]
        self.assertEqual(n, len(GEARS))

    def test_to_whitelist_matches_original_structure(self):
        for gear in GEARS:
            with self.subTest(gear=gear):
                db = gear_repo.to_whitelist(gear)
                self.assertEqual(set(db.keys()), set(WHITELIST[gear].keys()))
                for mname, mod in WHITELIST[gear].items():
                    self.assertEqual(db[mname]["type"], mod["type"])
                    self.assertEqual(set(db[mname]["params"].keys()), set(mod["params"].keys()))
                    for pname, rule in mod["params"].items():
                        got = db[mname]["params"][pname]
                        self.assertEqual(got["unit"], rule["unit"])
                        self.assertEqual(got.get("min"), rule.get("min"))
                        self.assertEqual(got.get("max"), rule.get("max"))
                        self.assertEqual(got.get("enum"), rule.get("enum"))
                        self.assertEqual(got["source"], rule.get("source", "spec") if rule.get("source") != "estimated" else "estimated")

    def test_unknown_gear_returns_empty(self):
        self.assertEqual(gear_repo.to_whitelist("no_such_gear"), {})

    def test_labels_exist_for_seed(self):
        for gear in GEARS:
            self.assertIn(gear, GEAR_LABELS)

    def test_user_gear_visible_only_to_owner(self):
        now = "2026-12-18 00:00:00"
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO gear_profiles (owner_user_id, gear_key, label, source, created_at, updated_at) "
                "VALUES (7, 'my_amp', 'My Amp', 'user_unverified', ?, ?)", (now, now))
            pid = cur.lastrowid
            mc = conn.execute("INSERT INTO gear_modules (profile_id, name, type_label, position) VALUES (?, 'Gain', 'Amp', 0)", (pid,))
            conn.execute(
                "INSERT INTO gear_params (module_id, name, unit, min_value, max_value, evidence, evidence_note) "
                "VALUES (?, 'Drive', '0~10', 0, 10, 'estimated', '매뉴얼 요약 문장')", (mc.lastrowid,))

        self.assertIn("Gain", gear_repo.to_whitelist("my_amp", owner_user_id=7))
        self.assertEqual(gear_repo.to_whitelist("my_amp", owner_user_id=8), {})
        self.assertEqual(gear_repo.to_whitelist("my_amp"), {})
        self.assertNotIn("my_amp", gear_repo.list_gear_keys(8))
        self.assertIn("my_amp", gear_repo.list_gear_keys(7))

    def test_owner_gear_overrides_seed_with_same_key(self):
        now = "2026-12-18 00:00:00"
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO gear_profiles (owner_user_id, gear_key, label, source, created_at, updated_at) "
                "VALUES (7, 'guitar_rig', 'My Rig', 'user_unverified', ?, ?)", (now, now))
        self.assertEqual(gear_repo.to_whitelist("guitar_rig", owner_user_id=7), {})
        self.assertIn("Jump", gear_repo.to_whitelist("guitar_rig", owner_user_id=8))

    def test_evidence_check_constraints_are_stored(self):
        """estimated 파라미터는 source=estimated 로 검증기에 전달된다 (원칙 6 변경 반영)."""
        with get_connection() as conn:
            rows = conn.execute("SELECT DISTINCT evidence FROM gear_params").fetchall()
        self.assertTrue({r["evidence"] for r in rows} <= {"seed_spec", "seed_recipe", "estimated", "verified"})


if __name__ == "__main__":
    unittest.main()
