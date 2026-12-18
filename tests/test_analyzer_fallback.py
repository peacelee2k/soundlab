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

    def test_loose_gemini_json_types_do_not_raise_validation_error(self):
        """Gemini가 null, 숫자, 리스트, 불완전한 key_sounds를 반환해도 ValidationError 없이 파싱한다."""
        loose = {
            "track_title": None,
            "artist": ["Nirvana"],
            "release_year": 1991,
            "genre": ["Grunge", "Alternative Rock"],
            "harmony": {
                "key": {"status": "estimated", "content": "F minor", "confidence": None, "details": ["파워코드 중심"]},
                "progression": {"status": "estimated", "content": ["F5", "Bb5", "Ab5", "Db5"], "confidence": 85, "source": None},
                "characteristics": {"status": "estimated", "content": "직선적", "source": {"name": "analysis"}},
            },
            "rhythm": {
                "bpm": 117,
                "time_signature": {"status": "estimated", "content": "4/4", "confidence": None},
                "groove_style": {"status": "estimated", "content": "스트레이트 8비트"},
            },
            "instruments": {
                "primary_instruments": ["Electric Guitar", "Bass", "Drums"],
                "layering": {"status": "estimated", "content": "클린 벌스 / 디스토션 코러스"},
                "vocal_style": {"status": "estimated", "content": "거친 록 보컬"},
            },
            "sound": {
                "tonal_balance": {"status": "estimated", "content": "중역 강조"},
                "saturation_distortion": {"status": "estimated", "content": "강한 디스토션"},
                "spatial_reverb_delay": {"status": "estimated", "content": "룸 리버브"},
            },
            "production": {
                "mix_balance": {"status": "estimated", "content": "드럼과 기타 전면 배치"},
                "producer_engineer": {"status": "fact", "content": "Butch Vig", "confidence": None},
                "recording_gear_studio": {"status": "estimated", "content": "Sound City Studios"},
            },
            "key_sounds": [
                {"name": "퍼즈 기타", "instrument": "Guitar", "description": "거친 디스토션 리프", "effects": "Distortion, Chorus"},
                {"name": "Grunge Riff", "effects_applied": [None, "Small Clone", 123], "is_verified": "false"},
                "invalid-string-entry",
            ],
            "key_sound_notes": "대표 사운드 추정 포함",
        }
        with mock.patch.object(MusicAnalyzer, "_call_gemini", return_value=loose):
            result = MusicAnalyzer(api_key="test-key", provider="gemini").analyze(_ctx())

        self.assertEqual(result.track_title, "Smells Like Teen Spirit")
        self.assertEqual(result.artist, "Nirvana")
        self.assertEqual(result.release_year, "1991")
        self.assertEqual(result.genre, "Grunge, Alternative Rock")
        self.assertEqual(result.harmony.key.confidence, "보통")
        self.assertEqual(result.harmony.key.details, "파워코드 중심")
        self.assertEqual(result.harmony.progression.content, "F5, Bb5, Ab5, Db5")
        self.assertEqual(result.rhythm.bpm.content, "117")
        self.assertEqual(result.instruments.primary_instruments.content, "Electric Guitar, Bass, Drums")
        self.assertEqual(len(result.key_sounds), 2)
        self.assertEqual(result.key_sounds[0].sound_id, "sound_1")
        self.assertEqual(result.key_sounds[0].instrument_type, "Guitar")
        self.assertEqual(result.key_sounds[0].tonal_characteristics, "거친 디스토션 리프")
        self.assertEqual(result.key_sounds[0].effects_applied, ["Distortion", "Chorus"])
        self.assertEqual(result.key_sounds[1].sound_id, "grunge_riff")
        self.assertEqual(result.key_sounds[1].effects_applied, ["Small Clone", "123"])
        self.assertFalse(result.key_sounds[1].is_verified)
        self.assertEqual(result.key_sound_notes, ["대표 사운드 추정 포함"])

    def test_null_key_sounds_and_list_wrapper_response(self):
        """key_sounds가 null이거나 응답이 배열로 감싸져 있어도 정상 파싱한다."""
        payload = _valid_json()
        payload["key_sounds"] = None
        payload["key_sound_notes"] = [None, 42, "메모"]
        with mock.patch.object(MusicAnalyzer, "_call_gemini", return_value=[payload]):
            result = MusicAnalyzer(api_key="test-key", provider="gemini").analyze(_ctx())
        self.assertEqual(result.key_sounds, [])
        self.assertEqual(result.key_sound_notes, ["42", "메모"])

    def test_system_prompt_includes_expected_schema_keys(self):
        """시스템 프롬프트에 기대 JSON 섹션과 key_sounds 필드명이 명시되어 있어야 한다."""
        from app.core.analyzer import ANALYSIS_SYSTEM_PROMPT
        for key in ("harmony", "rhythm", "instruments", "sound", "production", "key_sounds", "sound_id", "instrument_type"):
            self.assertIn(key, ANALYSIS_SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
