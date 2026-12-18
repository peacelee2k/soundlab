"""사용자별 라이브러리 분리 테스트 (저장소 계층 + API 계층).

- 다른 사용자의 트랙/레시피는 조회, 수정, 삭제가 모두 NotFound(404) 다.
- 같은 곡을 두 사용자가 저장해도 서로 섞이지 않는다.
- 소유자 컬럼 마이그레이션이 기존 DB 에 여러 번 적용되어도 안전하다.
"""
import os
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.gear_mapper import GearMapper
from app.db import repository
from app.db.database import init_db, get_connection
from app.db.repository import NotFoundError
from app.main import app
from tests.test_library import _analysis


class OwnerIsolationRepoTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("SOUNDCRAFT_DB_PATH")
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(self._tmp.name) / "owner.db")
        init_db()
        self.recipe = asdict(GearMapper().generate_fuzz_recipe("guitar_rig"))
        self.ids_a = repository.save_track_with_recipe(10, _analysis("Shared", "Band"), "guitar_rig", self.recipe, [])

    def tearDown(self):
        if self._old is None:
            os.environ.pop("SOUNDCRAFT_DB_PATH", None)
        else:
            os.environ["SOUNDCRAFT_DB_PATH"] = self._old
        self._tmp.cleanup()

    def test_other_user_cannot_get_track(self):
        with self.assertRaises(NotFoundError):
            repository.get_track(20, self.ids_a["track_id"])

    def test_other_user_list_is_empty(self):
        self.assertEqual(repository.list_tracks(20), [])
        self.assertEqual(len(repository.list_tracks(10)), 1)

    def test_other_user_cannot_modify_or_delete(self):
        tid, rid = self.ids_a["track_id"], self.ids_a["recipe_id"]
        with self.assertRaises(NotFoundError):
            repository.update_track_memo(20, tid, "해킹")
        with self.assertRaises(NotFoundError):
            repository.update_recipe(20, rid, "해킹", [])
        with self.assertRaises(NotFoundError):
            repository.delete_recipe(20, rid)
        with self.assertRaises(NotFoundError):
            repository.delete_track(20, tid)
        # 원래 소유자는 그대로 볼 수 있어야 한다
        self.assertEqual(repository.get_track(10, tid)["memo"], "")

    def test_same_song_is_separate_per_user(self):
        b = repository.save_track_with_recipe(20, _analysis("Shared", "Band"), "guitar_rig", self.recipe, [])
        self.assertNotEqual(self.ids_a["track_id"], b["track_id"])
        self.assertEqual(len(repository.list_tracks(10)), 1)
        self.assertEqual(len(repository.list_tracks(20)), 1)

    def test_find_recipe_id_is_scoped_to_owner(self):
        self.assertIsNotNone(repository.find_recipe_id(10, "Shared", "Band", "guitar_rig", self.recipe["sound_id"]))
        self.assertIsNone(repository.find_recipe_id(20, "Shared", "Band", "guitar_rig", self.recipe["sound_id"]))

    def test_migration_is_idempotent(self):
        init_db()
        init_db()
        with get_connection() as conn:
            cols = [r[1] for r in conn.execute("PRAGMA table_info(tracks)").fetchall()]
        self.assertEqual(cols.count("owner_user_id"), 1)


class OwnerIsolationApiTest(unittest.TestCase):
    """API 계층: 두 사용자가 서로의 라이브러리를 볼 수 없다."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("SOUNDCRAFT_DB_PATH")
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(self._tmp.name) / "owner_api.db")
        init_db()
        self.alice = self._login("alice_lib@test.co")
        self.bob = self._login("bob_lib@test.co")
        self.recipe = asdict(GearMapper().generate_fuzz_recipe("guitar_rig"))

    def tearDown(self):
        if self._old is None:
            os.environ.pop("SOUNDCRAFT_DB_PATH", None)
        else:
            os.environ["SOUNDCRAFT_DB_PATH"] = self._old
        self._tmp.cleanup()

    def _login(self, email):
        c = TestClient(app)
        c.post("/api/v2/auth/signup", json={"email": email, "password": "pw-owner-1234", "display_name": email})
        c.post("/api/v2/auth/login", json={"email": email, "password": "pw-owner-1234"})
        return c

    def test_bob_cannot_see_or_touch_alice_track(self):
        r = self.alice.post("/api/library/save", json={"analysis": _analysis("Alice Song", "A"), "gear": "guitar_rig"})
        self.assertEqual(r.status_code, 200, r.text)
        tid, rid = r.json()["track_id"], r.json()["recipe_id"]

        self.assertEqual(self.bob.get("/api/library").json()["tracks"], [])
        self.assertEqual(self.bob.get(f"/api/library/{tid}").status_code, 404)
        self.assertEqual(self.bob.put(f"/api/library/{tid}/memo", json={"memo": "x"}).status_code, 404)
        self.assertEqual(self.bob.put(f"/api/library/recipes/{rid}", json={"memo": "x", "overrides": []}).status_code, 404)
        self.assertEqual(self.bob.delete(f"/api/library/recipes/{rid}").status_code, 404)
        self.assertEqual(self.bob.delete(f"/api/library/{tid}").status_code, 404)

        # 앨리스의 데이터는 그대로 남아 있다
        self.assertEqual(len(self.alice.get("/api/library").json()["tracks"]), 1)

    def test_anonymous_still_rejected(self):
        self.assertEqual(TestClient(app).get("/api/library").status_code, 401)


if __name__ == "__main__":
    unittest.main()