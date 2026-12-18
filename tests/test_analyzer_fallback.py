"""LLM 응답이 스키마와 맞지 않을 때 규칙 기반 결과로 대체되는지 검증한다.

모든 LLM 호출은 mock 처리하므로 유료 호출이 발생하지 않는다.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.analyzer import MusicAnalyzer
from app.core.collector import TrackContext
from app.core.models import EvidenceStatus


def _ctx():
    return TrackContext(
        query_title="Smells Like Teen Spirit",
        query_artist="Nirvana",
        official_title="Smells Like Teen Spirit",
        official_artist="Nirvana",
        release_date="1991-09-10",
        genres=["Grunge"],
        facts=[],
        article_snippets=[],
        sources=["MusicBrainz"],
    )


def _valid_json():
    dim = {"status": "FACT", "content": "값", "details": "", "source": "test", "confidence": "high"}
    return {
        "track_title": "Smells Like Teen Spirit",
        "artist": "Nirvana",
        "release_year": "1991",
        "genre": "Grunge",
        "harmony": {"key": dim, "progression": dim, "characteristics": dim},
        "rhythm": {"bpm": dim, "time_signature": dim, "groove_style": dim},
        "instruments": {"primary_instruments": dim, "layering": dim, "vocal_style": dim},
        "sound": {"tonal_balance": dim, "saturation_distortion": dim, "spatial_reverb_delay": dim},
        "production": {"mix_balance": dim, "producer_engineer": dim, "recording_gear_studio": dim},
    }


class AnalyzerFallbackTest(unittest.TestCase):
    def _analyzer(self):
        # api_key 를 넣어야 _call_pickle 분기가 실행된다. 실제 호출은 mock 으로 막는다.
        return MusicAnalyzer(api_key="test-key-for-mock", provider="pickle")

    def test_valid_llm_response_is_used(self):
        with mock.patch.object(MusicAnalyzer, "_call_pickle", return_value=_valid_json()):
            result = self._analyzer().analyze(_ctx())
        self.assertEqual(result.analyzer_provider, "pickle")
        self.assertEqual(result.harmony.key.content, "값")

    def test_missing_section_keeps_llm_result_with_empty_section(self):
        """실제 장애 케이스: 'harmony' 누락. 전체를 버리지 않고 빈 섹션(UNVERIFIED)으로 채운다."""
        bad = _valid_json()
        del bad["harmony"]
        with mock.patch.object(MusicAnalyzer, "_call_pickle", return_value=bad):
            result = self._analyzer().analyze(_ctx())
        self.assertEqual(result.analyzer_provider, "pickle")
        self.assertEqual(result.harmony.key.status, EvidenceStatus.UNVERIFIED)
        self.assertEqual(result.harmony.key.content, "")

    def test_invalid_section_type_keeps_llm_result(self):
        bad = _valid_json()
        bad["rhythm"] = "not-a-dict"
        with mock.patch.object(MusicAnalyzer, "_call_pickle", return_value=bad):
            result = self._analyzer().analyze(_ctx())
        self.assertEqual(result.analyzer_provider, "pickle")
        self.assertEqual(result.rhythm.bpm.status, EvidenceStatus.UNVERIFIED)

    def test_string_item_becomes_fact_content(self):
        good = _valid_json()
        good["harmony"] = {"key": "E minor", "progression": "", "characteristics": None}
        with mock.patch.object(MusicAnalyzer, "_call_pickle", return_value=good):
            result = self._analyzer().analyze(_ctx())
        self.assertEqual(result.harmony.key.content, "E minor")
        self.assertEqual(result.harmony.key.status, EvidenceStatus.FACT)
        self.assertEqual(result.harmony.progression.status, EvidenceStatus.UNVERIFIED)

    def test_no_llm_response_raises_analysis_error(self):
        """AI 응답이 없으면 규칙 기반 빈 결과 대신 AnalysisError 를 던진다."""
        from app.core.analyzer import AnalysisError
        with mock.patch.object(MusicAnalyzer, "_call_pickle", return_value=None):
            with self.assertRaises(AnalysisError):
                self._analyzer().analyze(_ctx())


if __name__ == "__main__":
    unittest.main()
