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


class TestMusicAnalysisEngine(unittest.TestCase):
    def setUp(self):
        # 유료 LLM 호출 차단: 키를 None 으로 고정해 규칙 기반 폴백만 사용한다.
        self.analyzer = MusicAnalyzer(api_key="")
        self.analyzer.api_key = None

    def test_nirvana_fixture_analysis(self):
        ctx = SMELLS_LIKE
        self.assertTrue(len(ctx.facts) > 0)

        result = self.analyzer.analyze(ctx)
        self.assertIsInstance(result, MusicAnalysisResult)
        self.assertEqual(result.track_title, "Smells Like Teen Spirit")

        # 팩트와 추정 분리 검증
        self.assertEqual(result.production.producer_engineer.status, EvidenceStatus.FACT)
        self.assertIn("Butch Vig", result.production.producer_engineer.content)
        # 장르 이름으로 키를 추정하지 않는다 (원칙 6): 근거가 없으면 UNVERIFIED 이고 값은 비어 있다
        self.assertEqual(result.harmony.key.status, EvidenceStatus.UNVERIFIED)
        self.assertEqual(result.harmony.key.content, "")
        # 대표 사운드는 자료 근거가 있을 때만 생긴다 (장르 템플릿 사용 안 함, 계획 6.2)
        if not result.key_sounds:
            self.assertTrue(result.key_sound_notes)
        for ks in result.key_sounds:
            self.assertEqual(ks.evidence_level, "source_text")

    def test_take_on_me_fixture_analysis(self):
        result = self.analyzer.analyze(TAKE_ON_ME)
        # 자료에 악기 언급이 있을 때만 사운드가 생기므로, 있으면 근거 표시가 붙어야 한다
        for ks in result.key_sounds:
            self.assertEqual(ks.evidence_level, "source_text")
            self.assertTrue(ks.evidence_source)

    def test_billie_jean_fixture_analysis(self):
        result = self.analyzer.analyze(BILLIE_JEAN)
        for ks in result.key_sounds:
            self.assertEqual(ks.evidence_level, "source_text")
            self.assertTrue(ks.evidence_source)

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
