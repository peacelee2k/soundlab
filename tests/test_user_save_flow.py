"""로컬 실행 기준 사용자 흐름: 가입 -> 로그인 -> 분석 결과 저장 -> 사운드(라이브러리) 저장.

외부 수집과 AI 호출은 mock 처리한다.
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_tmp = tempfile.TemporaryDirectory()
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "save_flow.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.analyzer import MusicAnalyzer  # noqa: E402
from app.core.collector import MusicDataCollector, TrackContext  # noqa: E402
from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


def _ai_json():
    dim = {"status": "estimated", "content": "추정값", "details": "", "confidence": "중간"}
    return {
        "track_title": "Song", "artist": "Artist", "release_year": "2000", "genre": "Rock",
        "harmony": {"key": dim, "progression": dim, "characteristics": dim},
        "rhythm": {"bpm": dim, "time_signature": dim, "groove_style": dim},
        "instruments": {"primary_instruments": dim, "layering": dim, "vocal_style": dim},
        "sound": {"tonal_balance": dim, "saturation_distortion": dim, "spatial_reverb_delay": dim},
        "production": {"mix_balance": dim, "producer_engineer": dim, "recording_gear_studio": dim},
        "key_sounds": [], "key_sound_notes": [],
    }


def _ctx():
    return TrackContext(
        query_title="Song", query_artist="Artist", official_title="Song", official_artist="Artist",
        release_date="2000", genres=["Rock"], facts=[], article_snippets=[], sources=[],
    )


class UserSaveFlowTest(unittest.TestCase):
    def setUp(self):
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "save_flow.db")
        init_db()
        self.client = TestClient(app)
        patches = [
            mock.patch.object(MusicDataCollector, "collect", lambda self, t, a: _ctx()),
            mock.patch.object(MusicAnalyzer, "_call_gemini", return_value=_ai_json()),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _login(self, email):
        self.client.post("/api/v2/auth/signup", json={"email": email, "password": "pw-flow-1234", "display_name": "u"})
        r = self.client.post("/api/v2/auth/login", json={"email": email, "password": "pw-flow-1234"})
        self.assertEqual(r.status_code, 200, r.text)

    def test_signup_login_and_me(self):
        self._login("flow1@test.co")
        r = self.client.get("/api/v2/auth/me")
        self.assertEqual(r.status_code, 200)

    def test_analysis_save_round_trip(self):
        """로그인 사용자가 분석 결과를 저장하고 다시 불러온다."""
        self._login("flow2@test.co")
        analysis = self.client.post(
            "/api/search", json={"title": "Song", "artist": "Artist", "provider": "gemini", "api_key": "user-flow-key-1"}
        ).json()["data"]
        r = self.client.put("/api/v2/analysis", json={"analysis": analysis})
        self.assertEqual(r.status_code, 200, r.text)
        got = self.client.get("/api/v2/analysis")
        self.assertEqual(got.status_code, 200)
        self.assertEqual(got.json()["analysis"]["track_title"], "Song")

    def test_sound_save_to_library(self):
        """로그인 사용자가 분석 결과와 사운드(추천 설정)를 라이브러리에 저장한다."""
        self._login("flow3@test.co")
        analysis = self.client.post(
            "/api/search", json={"title": "Song", "artist": "Artist", "provider": "gemini", "api_key": "user-flow-key-2"}
        ).json()["data"]
        r = self.client.post("/api/library/save", json={"analysis": analysis, "gear": "guitar_rig"})
        self.assertEqual(r.status_code, 200, r.text)
        listing = self.client.get("/api/library")
        self.assertEqual(listing.status_code, 200)
        self.assertTrue(listing.json()["tracks"])
        xlsx = self.client.get("/api/library/export.xlsx")
        self.assertEqual(xlsx.status_code, 200)
        self.assertTrue(xlsx.content.startswith(b"PK"))

    def test_gear_save_list_delete_uses_insert_id_and_not_blocked_on_postgres(self):
        """장비 저장은 insert_id(Postgres RETURNING 호환)를 쓰며, Postgres 모드에서도 차단되지 않는다."""
        from app.readonly import _db_path_blocked
        with mock.patch.dict(os.environ, {"SOUNDCRAFT_DB_BACKEND": "postgres"}):
            self.assertFalse(_db_path_blocked("POST", "/api/gears"))
            self.assertFalse(_db_path_blocked("GET", "/api/gears"))
            self.assertFalse(_db_path_blocked("DELETE", "/api/gears/boss_ds1"))

        self._login("flow4@test.co")
        payload = {
            "gear_key": "boss_ds1_test",
            "label": "Boss DS-1",
            "vendor": "Boss",
            "model": "DS-1",
            "kind": "hardware",
            "modules": [{
                "name": "Distortion",
                "type_label": "Pedal",
                "params": [{
                    "name": "Tone", "unit": "0~10", "min_value": 0, "max_value": 10,
                    "evidence": "estimated", "evidence_note": "매뉴얼 기준 일반 노브 범위",
                }],
            }],
        }
        r = self.client.post("/api/gears", json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        gears = self.client.get("/api/gears").json()["gears"]
        self.assertTrue(any(g["gear_key"] == "boss_ds1_test" for g in gears))
        d = self.client.delete("/api/gears/boss_ds1_test")
        self.assertEqual(d.status_code, 200, d.text)


if __name__ == "__main__":
    unittest.main()
