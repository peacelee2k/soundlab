import io
import os
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openpyxl import load_workbook

from app.core.gear_mapper import GearMapper
from app.core.excel_exporter import build_library_workbook
from app.db import repository
from app.db.database import init_db
from app.db.repository import NotFoundError


def _analysis(title="Test Song", artist="Test Artist"):
    dim = {"status": "[FACT]", "content": "값", "details": "", "source": "test", "confidence": "high"}
    return {
        "track_title": title,
        "artist": artist,
        "release_year": "1994",
        "genre": "Grunge",
        "harmony": {"key": dim, "progression": dim, "characteristics": dim},
        "rhythm": {"bpm": dim, "time_signature": dim, "groove_style": dim},
        "instruments": {"primary_instruments": dim, "layering": dim, "vocal_style": dim},
        "sound": {"tonal_balance": dim, "saturation_distortion": dim, "spatial_reverb_delay": dim},
        "production": {"mix_balance": dim, "producer_engineer": dim, "recording_gear_studio": dim},
    }


OWNER = 1  # 저장소 테스트용 소유자 id (사용자별 분리는 test_library_owner.py 에서 검증)


class LibraryTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_env = os.environ.get("SOUNDCRAFT_DB_PATH")
        os.environ["SOUNDCRAFT_DB_PATH"] = str(Path(self._tmp.name) / "test.db")
        init_db()
        self.recipe = asdict(GearMapper().generate_fuzz_recipe("guitar_rig"))

    def tearDown(self):
        if self._old_env is None:
            os.environ.pop("SOUNDCRAFT_DB_PATH", None)
        else:
            os.environ["SOUNDCRAFT_DB_PATH"] = self._old_env
        self._tmp.cleanup()

    def first_param(self):
        block = self.recipe["signal_chain"][0]
        return block["order"], block["parameters"][0]


class TestRepositoryCRUD(LibraryTestBase):
    def test_save_and_get_roundtrip(self):
        order, p = self.first_param()
        ids = repository.save_track_with_recipe(
            OWNER, _analysis(), "guitar_rig", self.recipe,
            [{"module_order": order, "param_name": p["name"], "user_value": "9.9"}],
            recipe_memo="합주용",
        )
        track = repository.get_track(OWNER, ids["track_id"])
        self.assertEqual(track["title"], "Test Song")
        self.assertEqual(track["analysis"]["genre"], "Grunge")
        self.assertEqual(len(track["recipes"]), 1)
        rec = track["recipes"][0]
        self.assertEqual(rec["memo"], "합주용")
        self.assertEqual(len(rec["overrides"]), 1)
        self.assertEqual(rec["overrides"][0]["ai_value"], str(p["value"]))
        self.assertEqual(rec["overrides"][0]["user_value"], "9.9")

    def test_same_song_reuses_track_case_insensitive(self):
        a = repository.save_track_with_recipe(OWNER, _analysis("Song X", "Band Y"), "guitar_rig", self.recipe, [])
        b = repository.save_track_with_recipe(OWNER, _analysis("song x", "BAND Y"), "guitar_rig", self.recipe, [])
        self.assertEqual(a["track_id"], b["track_id"])
        self.assertNotEqual(a["recipe_id"], b["recipe_id"])
        self.assertEqual(len(repository.get_track(OWNER, a["track_id"])["recipes"]), 2)
        self.assertEqual(len(repository.list_tracks(OWNER)), 1)

    def test_list_tracks_counts_recipes(self):
        repository.save_track_with_recipe(OWNER, _analysis(), "guitar_rig", self.recipe, [])
        rows = repository.list_tracks(OWNER)
        self.assertEqual(rows[0]["recipe_count"], 1)

    def test_update_track_memo(self):
        ids = repository.save_track_with_recipe(OWNER, _analysis(), "guitar_rig", self.recipe, [])
        repository.update_track_memo(OWNER, ids["track_id"], "메모 수정")
        self.assertEqual(repository.get_track(OWNER, ids["track_id"])["memo"], "메모 수정")

    def test_update_recipe_replaces_overrides(self):
        order, p = self.first_param()
        ids = repository.save_track_with_recipe(
            OWNER, _analysis(), "guitar_rig", self.recipe,
            [{"module_order": order, "param_name": p["name"], "user_value": "1.1"}],
        )
        repository.update_recipe(OWNER, ids["recipe_id"], "새 메모", [])
        rec = repository.get_track(OWNER, ids["track_id"])["recipes"][0]
        self.assertEqual(rec["memo"], "새 메모")
        self.assertEqual(rec["overrides"], [])

    def test_delete_cascades_to_recipes_and_overrides(self):
        order, p = self.first_param()
        ids = repository.save_track_with_recipe(
            OWNER, _analysis(), "guitar_rig", self.recipe,
            [{"module_order": order, "param_name": p["name"], "user_value": "1.1"}],
        )
        repository.delete_track(OWNER, ids["track_id"])
        with self.assertRaises(NotFoundError):
            repository.get_track(OWNER, ids["track_id"])
        from app.db.database import get_connection
        with get_connection() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM param_overrides").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM saved_recipes").fetchone()[0], 0)

    def test_delete_recipe_only_removes_that_recipe(self):
        ids = repository.save_track_with_recipe(OWNER, _analysis(), "guitar_rig", self.recipe, [])
        repository.save_track_with_recipe(OWNER, _analysis(), "guitar_rig", self.recipe, [])
        repository.delete_recipe(OWNER, ids["recipe_id"])
        self.assertEqual(len(repository.get_track(OWNER, ids["track_id"])["recipes"]), 1)

    def test_not_found_errors(self):
        with self.assertRaises(NotFoundError):
            repository.get_track(OWNER, 999)
        with self.assertRaises(NotFoundError):
            repository.update_track_memo(OWNER, 999, "x")
        with self.assertRaises(NotFoundError):
            repository.update_recipe(OWNER, 999, "x", [])
        with self.assertRaises(NotFoundError):
            repository.delete_track(OWNER, 999)
        with self.assertRaises(NotFoundError):
            repository.delete_recipe(OWNER, 999)


class TestOverrideValidation(LibraryTestBase):
    def test_unknown_param_rejected(self):
        with self.assertRaises(ValueError):
            repository.save_track_with_recipe(
                OWNER, _analysis(), "guitar_rig", self.recipe,
                [{"module_order": 1, "param_name": "NO_SUCH_PARAM", "user_value": "1"}],
            )

    def test_unknown_module_rejected(self):
        _, p = self.first_param()
        with self.assertRaises(ValueError):
            repository.save_track_with_recipe(
                OWNER, _analysis(), "guitar_rig", self.recipe,
                [{"module_order": 999, "param_name": p["name"], "user_value": "1"}],
            )

    def test_empty_value_rejected(self):
        order, p = self.first_param()
        with self.assertRaises(ValueError):
            repository.save_track_with_recipe(
                OWNER, _analysis(), "guitar_rig", self.recipe,
                [{"module_order": order, "param_name": p["name"], "user_value": "   "}],
            )

    def test_same_as_ai_value_not_recorded(self):
        order, p = self.first_param()
        ids = repository.save_track_with_recipe(
            OWNER, _analysis(), "guitar_rig", self.recipe,
            [{"module_order": order, "param_name": p["name"], "user_value": str(p["value"])}],
        )
        self.assertEqual(repository.get_track(OWNER, ids["track_id"])["recipes"][0]["overrides"], [])

    def test_invalid_override_rolls_back_whole_save(self):
        order, p = self.first_param()
        before = len(repository.list_tracks(OWNER))
        with self.assertRaises(ValueError):
            repository.save_track_with_recipe(
                OWNER, _analysis("Rollback Song", "X"), "guitar_rig", self.recipe,
                [
                    {"module_order": order, "param_name": p["name"], "user_value": "7"},
                    {"module_order": order, "param_name": "BAD", "user_value": "1"},
                ],
            )
        self.assertEqual(len(repository.list_tracks(OWNER)), before)

    def test_duplicate_override_keeps_first(self):
        order, p = self.first_param()
        ids = repository.save_track_with_recipe(
            OWNER, _analysis(), "guitar_rig", self.recipe,
            [
                {"module_order": order, "param_name": p["name"], "user_value": "7"},
                {"module_order": order, "param_name": p["name"], "user_value": "8"},
            ],
        )
        ovs = repository.get_track(OWNER, ids["track_id"])["recipes"][0]["overrides"]
        self.assertEqual(len(ovs), 1)
        self.assertEqual(ovs[0]["user_value"], "7")


class TestExcelExport(LibraryTestBase):
    def _build(self, overrides=None, memo="", title="Test Song"):
        order, p = self.first_param()
        ov = overrides if overrides is not None else [
            {"module_order": order, "param_name": p["name"], "user_value": "7"}
        ]
        ids = repository.save_track_with_recipe(
            OWNER, _analysis(title), "guitar_rig", self.recipe, ov, recipe_memo=memo,
        )
        content = build_library_workbook([repository.get_track(OWNER, ids["track_id"])])
        return load_workbook(io.BytesIO(content)), order, p

    def test_three_sheets_with_expected_titles(self):
        wb, _, _ = self._build()
        self.assertEqual(wb.sheetnames, [
            "곡 개요 (Track Overview)",
            "음악 분석 (Music Analysis)",
            "사운드 레시피 (Sound Recipes)",
        ])

    def test_overview_row(self):
        wb, _, _ = self._build()
        ws = wb["곡 개요 (Track Overview)"]
        self.assertEqual(ws["A2"].value, "Test Song")
        self.assertEqual(ws["E2"].value, 1)  # 저장된 사운드 수

    def test_analysis_sheet_has_25_rows(self):
        wb, _, _ = self._build()
        ws = wb["음악 분석 (Music Analysis)"]
        # 행 수는 내용이 있는 항목 수와 같다 (빈 항목은 행으로 만들지 않음)
        analysis = _analysis("Test Song")
        from app.core.analysis_schema import to_v2
        expected = sum(
            1 for sec in to_v2(analysis)["sections"] for it in sec["items"] if it["content"]
        )
        self.assertEqual(ws.max_row - 1, expected)
        self.assertTrue(expected > 0)
        for row in range(2, ws.max_row + 1):
            self.assertTrue(ws.cell(row=row, column=6).value)  # 분석 내용 비어 있지 않음

    def test_recipe_sheet_shows_user_value_and_highlight(self):
        wb, _, p = self._build()
        ws = wb["사운드 레시피 (Sound Recipes)"]
        headers = [c.value for c in ws[1]]
        ai_col = headers.index("AI 추천값") + 1
        user_col = headers.index("사용자 수정값") + 1
        state_col = headers.index("수정 여부") + 1
        found = False
        for row in range(2, ws.max_row + 1):
            if ws.cell(row=row, column=6).value == p["name"]:
                found = True
                self.assertEqual(ws.cell(row=row, column=user_col).value, "7")
                self.assertEqual(ws.cell(row=row, column=state_col).value, "수정됨")
                self.assertEqual(ws.cell(row=row, column=ai_col).value, str(p["value"]))
                self.assertEqual(ws.cell(row=row, column=1).fill.fgColor.rgb[-6:], "FEF3C7")
        self.assertTrue(found)

    def test_formula_injection_is_stored_as_text(self):
        evil = '=HYPERLINK("http://x","go")'
        order, p = self.first_param()
        ids = repository.save_track_with_recipe(
            OWNER, _analysis(title=evil, artist="-1+1"), "guitar_rig", self.recipe,
            [{"module_order": order, "param_name": p["name"], "user_value": "7"}],
            recipe_memo=evil,
        )
        repository.update_track_memo(OWNER, ids["track_id"], "+cmd|' /C calc'!A0")
        content = build_library_workbook([repository.get_track(OWNER, ids["track_id"])])
        wb = load_workbook(io.BytesIO(content))

        # 셀 값이 수식(data_type 'f')으로 저장되지 않고 문자열로 남아야 한다
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    self.assertNotEqual(c.data_type, "f", f"{ws.title}!{c.coordinate} 수식으로 저장됨")

        overview = wb["곡 개요 (Track Overview)"]
        self.assertEqual(overview["A2"].value, evil)
        self.assertEqual(overview["B2"].value, "-1+1")
        recipe_ws = wb["사운드 레시피 (Sound Recipes)"]
        self.assertEqual(recipe_ws["M2"].value, evil)


if __name__ == "__main__":
    unittest.main()
