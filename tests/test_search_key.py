"""검색 API 의 AI 키 정책 테스트.

- 사용자 키(provider + api_key): 비로그인 허용, 키는 저장되지 않고 요청에만 쓰인다.
- 서버 키(키 없음): 로그인 필요 (비로그인 401).
- provider 없이 키만 오면 400, 형식이 틀리면 400.
- 검사 실패 시 외부 수집을 하지 않는다.
모든 외부 호출(수집, LLM)은 mock 처리한다.
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_tmp = tempfile.TemporaryDirectory()
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "search_key.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.collector import MusicDataCollector, TrackContext, CollectedFact  # noqa: E402
from app.core.analyzer import MusicAnalyzer  # noqa: E402
from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


def _ai_json():
    """AI 가 모든 항목을 채운 응답 (mock). 실제 호출은 하지 않는다."""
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
        release_date="2000", genres=["Rock"],
        facts=[CollectedFact("meta", "First Release Date", "2000", "MusicBrainz", "https://musicbrainz.org/x", True)],
        article_snippets=[], sources=["https://musicbrainz.org/x"],
    )


class SearchKeyPolicyTest(unittest.TestCase):
    def setUp(self):
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp.name) / "search_key.db")
        init_db()
        self.client = TestClient(app)
        # 외부 수집/LLM 차단
        self.collect = mock.patch.object(MusicDataCollector, "collect", lambda self, t, a: _ctx())
        self.collect.start()
        self.addCleanup(self.collect.stop)
        self.llm = mock.patch.object(MusicAnalyzer, "_call_gemini", return_value=_ai_json())
        self.llm.start()
        self.addCleanup(self.llm.stop)

    def _body(self, **extra):
        body = {"title": "Song", "artist": "Artist"}
        body.update(extra)
        return body

    def test_user_key_allowed_without_login(self):
        r = TestClient(app).post("/api/search", json=self._body(provider="gemini", api_key="user-key-12345"))
        self.assertEqual(r.status_code, 200, r.text)

    def test_user_key_is_used_for_that_request(self):
        with mock.patch.object(MusicAnalyzer, "_call_gemini", return_value=_ai_json()) as call:
            r = TestClient(app).post("/api/search", json=self._body(provider="gemini", api_key="user-key-12345"))
        self.assertTrue(call.called)
        self.assertEqual(r.status_code, 200, r.text)

    def test_user_key_is_not_stored(self):
        """사용자 키가 DB 나 설정 객체에 남지 않는다."""
        from app.config import settings
        before = (settings.GEMINI_API_KEY, settings.PICKLE_API_KEY)
        TestClient(app).post("/api/search", json=self._body(provider="gemini", api_key="secret-user-key-999"))
        self.assertEqual((settings.GEMINI_API_KEY, settings.PICKLE_API_KEY), before)
        from app.db.database import get_connection
        with get_connection() as conn:
            dump = " ".join(str(dict(row)) for t in ("v2_site_config", "v2_analyses", "v2_users") for row in conn.execute(f"SELECT * FROM {t}").fetchall())
        self.assertNotIn("secret-user-key-999", dump)

    def test_server_key_requires_login(self):
        r = TestClient(app).post("/api/search", json=self._body())
        self.assertEqual(r.status_code, 401, r.text)
        self.assertIn("로그인", r.json()["detail"])

    def test_server_key_works_after_login(self):
        c = TestClient(app)
        c.post("/api/v2/auth/signup", json={"email": "srvkey@test.co", "password": "pw-srvkey-1234", "display_name": "s"})
        c.post("/api/v2/auth/login", json={"email": "srvkey@test.co", "password": "pw-srvkey-1234"})
        r = c.post("/api/search", json=self._body(provider="gemini"))
        self.assertEqual(r.status_code, 200, r.text)

    def test_key_without_provider_rejected(self):
        r = TestClient(app).post("/api/search", json=self._body(api_key="user-key-12345"))
        self.assertEqual(r.status_code, 400)
        self.assertIn("제공자", r.json()["detail"])

    def test_unknown_provider_rejected(self):
        r = TestClient(app).post("/api/search", json=self._body(provider="mystery", api_key="user-key-12345"))
        self.assertEqual(r.status_code, 400)

    def test_bad_key_format_rejected(self):
        r = TestClient(app).post("/api/search", json=self._body(provider="gemini", api_key="short"))
        self.assertEqual(r.status_code, 400)
        r2 = TestClient(app).post("/api/search", json=self._body(provider="gemini", api_key="has space in key"))
        self.assertEqual(r2.status_code, 400)

    def test_validation_failure_skips_external_collection(self):
        """키 검사가 실패하면 외부 수집(collect)을 호출하지 않는다."""
        with mock.patch.object(MusicDataCollector, "collect", side_effect=AssertionError("should not collect")):
            r = TestClient(app).post("/api/search", json=self._body(api_key="user-key-12345"))
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()