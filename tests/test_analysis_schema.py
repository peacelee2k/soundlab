"""분석 스키마 v2 와 v1 호환 변환 테스트 (계획 문서 4장, 3단계 완료 기준).

- v1 (고정 5대 필드) 로드 -> v2 (sections) 로 변환
- v2 입력은 그대로 유지
- 입력 dict 는 변경되지 않음
- 저장 후 읽으면 v2, 기존 v1 행은 DB 에서 덮어쓰지 않음
"""
import copy
import json
import os
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from app.core.analysis_schema import DEFAULT_SECTIONS, SCHEMA_VERSION, to_v2, is_v2


def _dim(content="값", status="FACT"):
    return {"status": status, "content": content, "details": "", "source": "test", "confidence": "high"}


def v1_analysis():
    return {
        "track_title": "Smells Like Teen Spirit",
        "artist": "Nirvana",
        "release_year": "1991",
        "genre": "Grunge",
        "harmony": {"key": _dim("F"), "progression": _dim("F-Ab-Bb"), "characteristics": _dim("모달")},
        "rhythm": {"bpm": _dim("116"), "time_signature": _dim("4/4"), "groove_style": _dim("8비트")},
        "instruments": {"primary_instruments": _dim("기타"), "layering": _dim("2기타"), "vocal_style": _dim("절규", "INFERRED")},
        "sound": {"tonal_balance": _dim("중역"), "saturation_distortion": _dim("강함"), "spatial_reverb_delay": _dim("건조")},
        "production": {"mix_balance": _dim("밴드"), "producer_engineer": _dim("Butch Vig"), "recording_gear_studio": _dim("Sound City")},
        "key_sounds": [],
        "raw_facts_collected": [],
        "analyzer_provider": "gemini",
        "analyzed_at": "2026-01-01 00:00:00",
    }


class V1ToV2Test(unittest.TestCase):
    def test_v1_is_detected_as_not_v2(self):
        self.assertFalse(is_v2(v1_analysis()))

    def test_v1_converts_to_six_sections(self):
        out = to_v2(v1_analysis())
        self.assertEqual(out["schema_version"], SCHEMA_VERSION)
        self.assertEqual(out["converted_from"], 1)
        keys = [s["key"] for s in out["sections"]]
        # 기본 6개 영역 중 v1 에 대응 값이 있는 영역 (선율은 v1 에 없어 비어 있음 -> 제외)
        self.assertEqual(keys, ["harmony", "rhythm", "instrumentation", "sound"])

    def test_sound_section_merges_sound_and_production(self):
        out = to_v2(v1_analysis())
        sound = next(s for s in out["sections"] if s["key"] == "sound")
        labels = [i["label"] for i in sound["items"]]
        self.assertIn("톤 밸런스", labels)
        self.assertIn("녹음 스튜디오/장비", labels)
        self.assertEqual(len(sound["items"]), 6)

    def test_status_and_source_preserved(self):
        out = to_v2(v1_analysis())
        inst = next(s for s in out["sections"] if s["key"] == "instrumentation")
        vocal = next(i for i in inst["items"] if i["label"] == "보컬")
        self.assertEqual(vocal["status"], "INFERRED")
        self.assertEqual(vocal["sources"][0]["title"], "test")
        self.assertIsNone(vocal["sources"][0]["url"])

    def test_invalid_status_becomes_unverified(self):
        src = v1_analysis()
        src["harmony"]["key"]["status"] = "[FACT]"
        out = to_v2(src)
        harmony = next(s for s in out["sections"] if s["key"] == "harmony")
        self.assertEqual(harmony["items"][0]["status"], "UNVERIFIED")

    def test_input_is_not_mutated(self):
        src = v1_analysis()
        before = copy.deepcopy(src)
        to_v2(src)
        self.assertEqual(src, before)

    def test_v2_input_passes_through(self):
        v2 = to_v2(v1_analysis())
        self.assertIs(to_v2(v2), v2)

    def test_default_sections_are_six(self):
        self.assertEqual(len(DEFAULT_SECTIONS), 6)
        self.assertEqual([t for _, t in DEFAULT_SECTIONS],
                         ["선율", "화성", "리듬", "곡의 구성", "악기 및 편곡", "사운드"])

    def test_no_five_dimension_wording_in_titles(self):
        for _, title in DEFAULT_SECTIONS:
            self.assertNotIn("5대", title)


class StorageCompatTest(unittest.TestCase):
    """DB 저장/조회: 새 저장은 v2, 기존 v1 행은 조회 시 v2 로 보이고 원본 JSON 은 유지."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("SOUNDCRAFT_DB_PATH")
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(self._tmp.name) / "schema.db")
        from app.db.database import init_db
        init_db()

    def tearDown(self):
        if self._old is None:
            os.environ.pop("SOUNDCRAFT_DB_PATH", None)
        else:
            os.environ["SOUNDCRAFT_DB_PATH"] = self._old
        self._tmp.cleanup()

    def test_new_save_is_v2_and_v1_row_stays_raw(self):
        from app.core.gear_mapper import GearMapper
        from app.db import repository
        from app.db.database import get_connection

        recipe = asdict(GearMapper().generate_fuzz_recipe("guitar_rig"))
        # 1) v1 행을 직접 기록 (기존 데이터 시뮬레이션)
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO tracks (owner_user_id, title, artist, release_year, genre, analysis_json, memo, created_at, updated_at) "
                "VALUES (1, 'Old', 'Band', '1991', 'Grunge', ?, '', 'x', 'x')",
                (json.dumps(v1_analysis(), ensure_ascii=False),),
            )
            old_id = cur.lastrowid
            raw_before = conn.execute("SELECT analysis_json FROM tracks WHERE id=?", (old_id,)).fetchone()[0]

        # 2) 조회는 v2 로 보이지만 DB 원본은 그대로
        track = repository.get_track(1, old_id)
        self.assertEqual(track["analysis"]["schema_version"], SCHEMA_VERSION)
        with get_connection() as conn:
            raw_after = conn.execute("SELECT analysis_json FROM tracks WHERE id=?", (old_id,)).fetchone()[0]
        self.assertEqual(raw_before, raw_after)

        # 3) 새로 저장하면 v2 로 기록된다
        ids = repository.save_track_with_recipe(1, v1_analysis() | {"track_title": "New"}, "guitar_rig", recipe, [])
        with get_connection() as conn:
            stored = json.loads(conn.execute("SELECT analysis_json FROM tracks WHERE id=?", (ids["track_id"],)).fetchone()[0])
        self.assertEqual(stored["schema_version"], SCHEMA_VERSION)


if __name__ == "__main__":
    unittest.main()
