"""규칙 기반 폴백이 장르 이름만으로 음악 값을 추정하지 않는지 확인한다 (원칙 6, 계획 6.2)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.analyzer import MusicAnalyzer
from app.core.collector import TrackContext

MUSIC_FIELDS = [
    ("harmony", "key"), ("harmony", "progression"), ("harmony", "characteristics"),
    ("rhythm", "bpm"), ("rhythm", "time_signature"), ("rhythm", "groove_style"),
    ("instruments", "primary_instruments"), ("instruments", "layering"), ("instruments", "vocal_style"),
    ("sound", "tonal_balance"), ("sound", "saturation_distortion"), ("sound", "spatial_reverb_delay"),
    ("production", "mix_balance"),
]


def _ctx(genres):
    return TrackContext(
        query_title="Song", query_artist="Artist",
        official_title="Song", official_artist="Artist",
        release_date="1991-01-01", genres=genres, facts=[],
        article_snippets=[], sources=["MusicBrainz"],
    )


class FallbackNoGuessTest(unittest.TestCase):
    def _run(self, genres):
        return MusicAnalyzer(api_key=None, provider="pickle")._generate_rule_based_fallback(_ctx(genres))

    def test_genre_names_do_not_fill_music_values(self):
        # 장르 분기가 있던 세 가지 장르(그런지, 펑크/디스코, 신스팝)와 기타 장르
        for genres in (["Grunge"], ["Funk"], ["Synth-pop"], ["Jazz"]):
            with self.subTest(genres=genres):
                out = self._run(genres)
                for section, field in MUSIC_FIELDS:
                    item = out[section][field]
                    self.assertEqual(item["content"], "", f"{section}.{field} 에 추정 값이 들어 있음")
                    self.assertEqual(item["status"], "UNVERIFIED")

    def test_no_hardcoded_gear_or_key_text_in_output(self):
        out = self._run(["Grunge"])
        text = repr(out)
        for banned in ("F Minor", "116", "Fender", "Juno", "Mustang", "Neve"):
            self.assertNotIn(banned, text)

    def test_key_sounds_still_come_from_evidence_only(self):
        out = self._run(["Grunge"])
        self.assertEqual(out["key_sounds"], [])


if __name__ == "__main__":
    unittest.main()
