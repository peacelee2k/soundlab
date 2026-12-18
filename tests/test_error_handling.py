"""6단계 오류 처리 테스트.

외부 네트워크 없이 검증하기 위해 수집기의 HTTP 호출을 대체한다.
- 네트워크 단절 -> 503 + 안내 문구
- 곡 없음 -> 404 + 안내 문구
- 특수문자(따옴표, 역슬래시) 곡명 -> 쿼리 이스케이프, 서버 오류 없음
- 잘못된 입력 -> 400
"""
import os
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# 테스트용 임시 DB (사용자 DB 보호)
_tmp = tempfile.mkdtemp(prefix="soundcraft_err_")
os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(_tmp) / "err.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.core import collector as collector_mod  # noqa: E402
from app.core.collector import ExternalServiceError, MusicDataCollector, escape_lucene  # noqa: E402
from app.api import search as search_api  # noqa: E402


class TestEscape(unittest.TestCase):
    def test_escape_quotes_and_backslash(self):
        self.assertEqual(escape_lucene('He said "hi"'), 'He said \\"hi\\"')
        self.assertEqual(escape_lucene("a\\b"), "a\\\\b")

    def test_musicbrainz_query_contains_escaped_quotes(self):
        captured = []

        def fake_get(self, url):
            captured.append(url)
            return {"recordings": []}

        with mock.patch.object(MusicDataCollector, "_http_get_json", fake_get):
            MusicDataCollector().query_musicbrainz('Say "Hello"', "Artist")
        decoded = urllib.parse.unquote(captured[0])
        self.assertIn('recording:"Say \\"Hello\\""', decoded)


class TestCollectorNetwork(unittest.TestCase):
    def test_http_failure_raises_external_error(self):
        def boom(req, timeout=None):
            raise OSError("network unreachable")

        with mock.patch.object(collector_mod.urllib.request, "urlopen", boom):
            with self.assertRaises(ExternalServiceError):
                MusicDataCollector()._http_get_json("https://example.invalid/x")

    def test_invalid_json_returns_none_not_error(self):
        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"<html>not json</html>"

        with mock.patch.object(collector_mod.urllib.request, "urlopen", lambda req, timeout=None: FakeResp()):
            self.assertIsNone(MusicDataCollector()._http_get_json("https://example.invalid/x"))

    def test_collect_raises_when_both_sources_unreachable(self):
        def fail(self, *a, **k):
            raise ExternalServiceError("offline")

        with mock.patch.object(MusicDataCollector, "query_musicbrainz", fail), \
             mock.patch.object(MusicDataCollector, "query_wikipedia", fail):
            with self.assertRaises(ExternalServiceError):
                MusicDataCollector().collect("Song", "Artist")

    def test_collect_continues_when_one_source_unreachable(self):
        def mb_fail(self, *a, **k):
            raise ExternalServiceError("offline")

        wiki_ok = {"found": True, "page_title": "Song", "page_url": "https://en.wikipedia.org/wiki/Song",
                   "facts": [], "snippets": ["some text"]}
        with mock.patch.object(MusicDataCollector, "query_musicbrainz", mb_fail), \
             mock.patch.object(MusicDataCollector, "query_wikipedia", lambda self, t, a: wiki_ok):
            ctx = MusicDataCollector().collect("Song", "Artist")
        self.assertEqual(ctx.article_snippets, ["some text"])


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


class TestSearchApi(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        # 검색 API 의 성공 경로는 사용자 키(비로그인 허용) 방식으로 호출한다. 실제 LLM 호출은 mock 처리한다.
        self._user_key = {"api_key": "user-test-key-123", "provider": "gemini"}
        self._llm_off = [
            mock.patch("app.core.analyzer.MusicAnalyzer._call_gemini", return_value=_ai_json()),
            mock.patch("app.core.analyzer.MusicAnalyzer._call_openai", return_value=_ai_json()),
            mock.patch("app.core.analyzer.MusicAnalyzer._call_anthropic", return_value=_ai_json()),
            mock.patch("app.core.analyzer.MusicAnalyzer._call_pickle", return_value=_ai_json()),
        ]
        for p in self._llm_off:
            p.start()
            self.addCleanup(p.stop)

    def test_empty_input_returns_400(self):
        r = self.client.post("/api/search", json={"title": "  ", "artist": "x"})
        self.assertEqual(r.status_code, 400)

    def test_network_failure_still_analyzes_with_ai(self):
        """자료 수집이 실패해도 곡 이름과 아티스트만으로 AI 분석을 진행한다 (200)."""
        def fail(self, title, artist):
            raise ExternalServiceError("offline")

        with mock.patch.object(MusicDataCollector, "collect", fail):
            r = self.client.post("/api/search", json={"title": "Song", "artist": "Artist", **self._user_key})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["status"], "success")

    def test_unknown_song_still_analyzes_with_ai(self):
        """자료에 곡이 없어도 AI가 추정으로 분석한다 (404 대신 200)."""
        from app.core.collector import TrackContext

        empty = TrackContext(query_title="Nope", query_artist="Nobody", official_title="Nope",
                             official_artist="Nobody", release_date=None, genres=[], facts=[],
                             article_snippets=[], sources=[])

        with mock.patch.object(MusicDataCollector, "collect", lambda self, t, a: empty):
            r = self.client.post("/api/search", json={"title": "Nope", "artist": "Nobody", **self._user_key})
        self.assertEqual(r.status_code, 200, r.text)

    def test_special_characters_do_not_crash(self):
        """따옴표·역슬래시가 포함된 곡명도 500 없이 처리된다 (오프라인 분석 경로)."""
        from app.core.collector import TrackContext, CollectedFact

        ctx = TrackContext(
            query_title='Say "Hi" \\ ok', query_artist="O'Brien & Co",
            official_title='Say "Hi" \\ ok', official_artist="O'Brien & Co",
            release_date="1991", genres=["Rock"],
            facts=[CollectedFact("meta", "First Release Date", "1991", "MusicBrainz", "https://musicbrainz.org/x", True)],
            article_snippets=[], sources=["https://musicbrainz.org/x"],
        )
        with mock.patch.object(MusicDataCollector, "collect", lambda self, t, a: ctx):
            r = self.client.post("/api/search", json={"title": 'Say "Hi" \\ ok', "artist": "O'Brien & Co", **self._user_key})
        self.assertNotEqual(r.status_code, 500, r.text)
        self.assertEqual(r.status_code, 200, r.text)


if __name__ == "__main__":
    unittest.main()
