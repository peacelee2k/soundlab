"""곡별 대표 사운드 추출 테스트 (계획 6.2, 5단계 1차). 외부 수집 없이 가짜 자료로 검증한다."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.collector import CollectedFact, TrackContext
from app.core.key_sounds import extract_key_sounds
from app.core.analyzer import MusicAnalyzer


def _ctx(title, artist, genres=None, facts_text=(), snippets=(), sources=("Wikipedia",)):
    facts = [
        CollectedFact(category="composition", field="Note", value=t, source_name="Wikipedia", source_url="u")
        for t in facts_text
    ]
    return TrackContext(
        query_title=title, query_artist=artist, official_title=title, official_artist=artist,
        release_date="1991", genres=list(genres or []), facts=facts,
        article_snippets=list(snippets), sources=list(sources),
    )


class ExtractKeySoundsTest(unittest.TestCase):
    def test_different_songs_get_different_sounds(self):
        a = _ctx("A", "X", snippets=["The track features a distorted guitar riff and a driving bass."])
        b = _ctx("B", "Y", snippets=["A bright synthesizer lead carries the melody over a drum machine."])
        ids_a = {k["sound_id"] for k in extract_key_sounds(a)[0]}
        ids_b = {k["sound_id"] for k in extract_key_sounds(b)[0]}
        self.assertIn("distorted_guitar", ids_a)
        self.assertIn("synth_lead", ids_b)
        self.assertNotEqual(ids_a, ids_b)

    def test_no_evidence_returns_empty_with_note(self):
        ctx = _ctx("Unknown", "Nobody", genres=["Grunge"], snippets=["A band released a record in 1991."])
        sounds, notes = extract_key_sounds(ctx)
        self.assertEqual(sounds, [])
        self.assertTrue(notes)
        self.assertIn("자료 부족", notes[0])

    def test_genre_alone_does_not_create_sounds(self):
        # 장르 템플릿(예: Grunge -> 디스토션 기타)은 근거가 아니므로 사운드를 만들지 않는다
        ctx = _ctx("Smells Like Teen Spirit", "Nirvana", genres=["Grunge", "Synth-pop"], snippets=[])
        sounds, notes = extract_key_sounds(ctx)
        self.assertEqual(sounds, [])
        self.assertTrue(notes)

    def test_each_sound_has_evidence_fields(self):
        ctx = _ctx("A", "X", snippets=["Heavy distortion on the rhythm guitar."], sources=("Wikipedia",))
        sounds, _ = extract_key_sounds(ctx)
        # 한 문장에 '디스토션'과 '기타'가 모두 있으면 두 사운드가 각각 근거를 갖는다
        self.assertTrue(sounds)
        for s in sounds:
            self.assertEqual(s["evidence_level"], "source_text")
            self.assertEqual(s["evidence_source"], "Wikipedia")
            self.assertTrue(s["evidence_quote"])
            self.assertFalse(s["is_verified"])

    def test_same_instrument_listed_once(self):
        ctx = _ctx("A", "X", snippets=["Guitar riff.", "Another electric guitar part."])
        ids = [k["sound_id"] for k in extract_key_sounds(ctx)[0]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_fact_value_is_also_evidence(self):
        ctx = _ctx("A", "X", facts_text=["Drum kit and piano sessions."])
        ids = {k["sound_id"] for k in extract_key_sounds(ctx)[0]}
        self.assertIn("drum_kit", ids)
        self.assertIn("keys", ids)


class FallbackUsesEvidenceTest(unittest.TestCase):
    """규칙 기반 폴백 결과의 key_sounds 가 근거에서만 나온다 (analyzer 연결 확인)."""

    def test_fallback_has_no_genre_template_sounds(self):
        ctx = _ctx("Smells Like Teen Spirit", "Nirvana", genres=["Grunge"], snippets=[])
        analyzer = MusicAnalyzer(api_key="")
        analyzer.api_key = None
        result = analyzer.analyze(ctx)
        self.assertEqual(result.key_sounds, [])
        self.assertTrue(result.key_sound_notes)
        self.assertNotIn("fuzz_chorus_guitar", [k.sound_id for k in result.key_sounds])

    def test_fallback_sounds_carry_evidence(self):
        ctx = _ctx("A", "X", snippets=["A fuzz guitar opens the track."])
        analyzer = MusicAnalyzer(api_key="")
        analyzer.api_key = None
        result = analyzer.analyze(ctx)
        self.assertTrue(result.key_sounds)
        for k in result.key_sounds:
            self.assertEqual(k.evidence_level, "source_text")
            self.assertFalse(k.is_verified)
        self.assertEqual(result.key_sound_notes, [])


if __name__ == "__main__":
    unittest.main()
