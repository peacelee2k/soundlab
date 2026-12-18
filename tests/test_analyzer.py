"""분석 엔진 테스트. 외부 API(MusicBrainz, Wikipedia)는 호출하지 않고 고정 픽스처를 쓴다.

이유: 공개 API 일시 장애(503, 429)로 테스트가 흔들리지 않도록 하기 위함이다.
수집 자체의 실제 동작은 test_collector_retry 가 가짜 응답으로 검증한다.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.collector import CollectedFact, MusicDataCollector, TrackContext  # noqa: E402
from app.core.analyzer import MusicAnalyzer  # noqa: E402
from app.core.models import EvidenceStatus, MusicAnalysisResult  # noqa: E402


def _fixture_ctx(title, artist, release_date, genres, facts, snippets):
    """수집기 결과(TrackContext)와 같은 형태의 고정 데이터."""
    return TrackContext(
        query_title=title, query_artist=artist,
        official_title=title, official_artist=artist,
        release_date=release_date, genres=genres,
        facts=[CollectedFact(category=c, field=f, value=v, source_name="Wikipedia",
                             source_url="https://en.wikipedia.org/wiki/Fixture", is_official=True)
               for c, f, v in facts],
        article_snippets=snippets,
        sources=["Wikipedia (fixture)"],
    )


SMELLS_LIKE = _fixture_ctx(
    "Smells Like Teen Spirit", "Nirvana", "1991-09-10", ["Grunge"],
    [("production", "Producer", "Butch Vig"),
     ("production", "Studio", "Sound City Studios"),
     ("meta", "Released", "1991")],
    ["Smells Like Teen Spirit is a song by the American rock band Nirvana."],
)

TAKE_ON_ME = _fixture_ctx(
    "Take On Me", "A-ha", "1984-09-25", ["Synth-pop"],
    [("meta", "Released", "1985")],
    ["The song features a synthesizer riff and is known for its video."],
)

BILLIE_JEAN = _fixture_ctx(
    "Billie Jean", "Michael Jackson", "1983-01-02", ["Post-disco"],
    [("production", "Producer", "Quincy Jones")],
    ["Billie Jean is a song with a driving bassline and a drum machine groove."],
)


def _full_ai_json(title, artist):
    """AI가 모든 항목을 채워 돌려준 응답 (mock). 실제 호출은 하지 않는다."""
    dim = {"status": "estimated", "content": "추정값", "details": "", "confidence": "중간"}
    return {
        "track_title": title, "artist": artist, "release_year": "1991", "genre": "Rock",
        "harmony": {"key": dim, "progression": dim, "characteristics": dim},
        "rhythm": {"bpm": dim, "time_signature": dim, "groove_style": dim},
        "instruments": {"primary_instruments": dim, "layering": dim, "vocal_style": dim},
        "sound": {"tonal_balance": dim, "saturation_distortion": dim, "spatial_reverb_delay": dim},
        "production": {
            "mix_balance": dim,
            "producer_engineer": {"status": "fact", "content": "Butch Vig", "confidence": "높음"},
            "recording_gear_studio": dim,
        },
        "key_sounds": [],
        "key_sound_notes": [],
    }


class TestMusicAnalysisEngine(unittest.TestCase):
    def _analyze_with_ai(self, ctx):
        analyzer = MusicAnalyzer(api_key="test-key-for-mock", provider="pickle")
        with mock.patch.object(MusicAnalyzer, "_call_pickle",
                               return_value=_full_ai_json(ctx.official_title, ctx.official_artist)):
            return analyzer.analyze(ctx)

    def test_no_key_raises_instead_of_empty_result(self):
        """키가 없으면 빈 결과를 만들지 않고 AnalysisError 를 던진다."""
        from app.core.analyzer import AnalysisError
        analyzer = MusicAnalyzer(api_key="")
        analyzer.api_key = None
        with self.assertRaises(AnalysisError):
            analyzer.analyze(SMELLS_LIKE)

    def test_ai_fills_every_item_as_estimate(self):
        """AI 한 번 호출로 모든 항목이 채워지고, 추정 항목은 INFERRED 로 표시된다."""
        result = self._analyze_with_ai(SMELLS_LIKE)
        self.assertIsInstance(result, MusicAnalysisResult)
        self.assertEqual(result.harmony.key.content, "추정값")
        self.assertEqual(result.harmony.key.status, EvidenceStatus.INFERRED)
        self.assertEqual(result.rhythm.bpm.status, EvidenceStatus.INFERRED)
        self.assertEqual(result.production.producer_engineer.status, EvidenceStatus.FACT)

    def test_collected_fact_still_used_when_ai_leaves_blank(self):
        """AI가 비워 둔 항목은 수집 원문 값으로 채운다 (추측 아님)."""
        analyzer = MusicAnalyzer(api_key="test-key-for-mock", provider="pickle")
        raw = _full_ai_json(SMELLS_LIKE.official_title, SMELLS_LIKE.official_artist)
        raw["production"]["recording_gear_studio"] = {"status": "", "content": ""}
        with mock.patch.object(MusicAnalyzer, "_call_pickle", return_value=raw):
            result = analyzer.analyze(SMELLS_LIKE)
        self.assertIn("Sound City", result.production.recording_gear_studio.content)

    def test_take_on_me_and_billie_jean_fixtures(self):
        for ctx in (TAKE_ON_ME, BILLIE_JEAN):
            result = self._analyze_with_ai(ctx)
            self.assertEqual(result.track_title, ctx.official_title)
            self.assertEqual(result.rhythm.bpm.content, "추정값")

    def test_collector_path_uses_fixture_not_network(self):
        """collect() 경로가 네트워크 없이 고정 응답으로 TrackContext 를 만드는지 확인."""
        mb = {"found": True, "title": "Smells Like Teen Spirit", "artist": "Nirvana",
              "release_date": "1991-09-10", "tags": ["grunge"], "releases": [], "source_url": "https://musicbrainz.org/recording/x"}
        wiki = {"found": True, "facts": [
            {"category": "production", "field": "Producer", "value": "Butch Vig", "source_name": "Wikipedia",
             "source_url": "https://en.wikipedia.org/wiki/Smells_Like_Teen_Spirit", "is_official": True}],
            "snippets": ["Smells Like Teen Spirit is a song by Nirvana."]}
        with mock.patch.object(MusicDataCollector, "query_musicbrainz", return_value=mb), \
             mock.patch.object(MusicDataCollector, "query_wikipedia", return_value=wiki):
            ctx = MusicDataCollector().collect("Smells Like Teen Spirit", "Nirvana")
        self.assertTrue(any(f.value == "Butch Vig" for f in ctx.facts))


if __name__ == "__main__":
    unittest.main()
