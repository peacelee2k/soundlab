"""AI 레시피 검증기 단위 테스트 (외부 API 없음)."""
import unittest
from dataclasses import asdict

from app.core.gear_mapper import GearMapper
from app.core.gear_whitelist import WHITELIST, GEARS
from app.core.recipe_validator import validate_recipe


def _block(module, params):
    return {"module_name": module, "parameters": params}


def _p(name, value, purpose="", tip=""):
    return {"name": name, "value": value, "purpose": purpose, "tuning_tip": tip}


class ValidatorTest(unittest.TestCase):
    def test_valid_recipe_is_ready(self):
        raw = {"signal_chain": [
            _block("Saturator", [_p("Drive", "+14.5"), _p("Curve Type", "Sinoid Fold"), _p("Output", "-9.5")]),
            _block("Auto Filter", [_p("Frequency", "5.2"), _p("Circuit Type", "MS2")]),
        ]}
        r = validate_recipe("ableton", raw)
        self.assertEqual(r.status, "ready")
        self.assertEqual(r.rejected, [])
        self.assertEqual(len(r.accepted_chain), 2)
        # 채택 항목에는 단위와 근거가 붙는다
        drive = r.accepted_chain[0]["parameters"][0]
        self.assertEqual(drive["unit"], "dB")
        self.assertEqual(drive["source"], "spec")

    def test_unknown_module_rejected(self):
        raw = {"signal_chain": [_block("Big Fuzz Pro", [_p("Fuzz", "5")])]}
        r = validate_recipe("guitar_rig", raw)
        self.assertEqual(r.status, "error")
        self.assertEqual(r.rejected[0].reason, "module_not_in_whitelist")

    def test_unknown_param_rejected_others_kept(self):
        raw = {"signal_chain": [_block("Jump", [_p("Gain Knob", "7"), _p("Master", "8")])]}
        r = validate_recipe("guitar_rig", raw)
        self.assertEqual(r.status, "partial")
        self.assertEqual([x.reason for x in r.rejected], ["not_in_whitelist"])
        self.assertEqual([p["name"] for p in r.accepted_chain[0]["parameters"]], ["Master"])

    def test_empty_value_rejected(self):
        raw = {"signal_chain": [_block("Jump", [_p("Master", ""), _p("Bass", "   ")])]}
        r = validate_recipe("guitar_rig", raw)
        self.assertEqual(r.status, "error")
        self.assertEqual({x.reason for x in r.rejected}, {"empty"})

    def test_non_numeric_rejected(self):
        raw = {"signal_chain": [_block("Jump", [_p("Master", "loud"), _p("Bass", "5")])]}
        r = validate_recipe("guitar_rig", raw)
        self.assertEqual(r.status, "partial")
        self.assertEqual(r.rejected[0].reason, "not_numeric")

    def test_out_of_range_rejected(self):
        # Guitar Rig 노브는 0~10
        raw = {"signal_chain": [_block("Jump", [_p("Master", "11"), _p("Bass", "5")])]}
        r = validate_recipe("guitar_rig", raw)
        self.assertEqual(r.rejected[0].reason, "out_of_range")
        self.assertEqual(r.accepted_chain[0]["parameters"][0]["name"], "Bass")

    def test_saturator_drive_limit_is_36db(self):
        ok = validate_recipe("ableton", {"signal_chain": [_block("Saturator", [_p("Drive", "36")])]})
        self.assertEqual(ok.status, "ready")
        bad = validate_recipe("ableton", {"signal_chain": [_block("Saturator", [_p("Drive", "40")])]})
        self.assertEqual(bad.status, "error")
        self.assertEqual(bad.rejected[0].reason, "out_of_range")

    def test_enum_value_must_match(self):
        raw = {"signal_chain": [_block("Saturator", [_p("Curve Type", "Fuzz Face")])]}
        r = validate_recipe("ableton", raw)
        self.assertEqual(r.status, "error")
        self.assertEqual(r.rejected[0].reason, "not_in_enum")

    def test_duplicate_param_keeps_first(self):
        raw = {"signal_chain": [_block("Jump", [_p("Master", "8"), _p("Master", "2")])]}
        r = validate_recipe("guitar_rig", raw)
        self.assertEqual(r.status, "partial")
        self.assertEqual(r.rejected[0].reason, "duplicate")
        self.assertEqual(r.accepted_chain[0]["parameters"][0]["value"], "8")

    def test_gear_module_mismatch_rejected(self):
        # Jump 은 Guitar Rig 모듈이므로 Ableton 에서는 거부
        raw = {"signal_chain": [_block("Jump", [_p("Master", "8")])]}
        r = validate_recipe("ableton", raw)
        self.assertEqual(r.status, "error")

    def test_unsupported_gear_is_error(self):
        r = validate_recipe("fender_twin", {"signal_chain": [_block("Jump", [_p("Master", "8")])]})
        self.assertEqual(r.status, "error")
        self.assertEqual(r.rejected[0].reason, "gear_not_supported")

    def test_missing_chain_is_error(self):
        self.assertEqual(validate_recipe("ableton", {}).status, "error")
        self.assertEqual(validate_recipe("ableton", {"signal_chain": []}).status, "error")

    def test_uncertainty_and_basis_pass_through(self):
        raw = {"signal_chain": [_block("Jump", [_p("Master", "8")])],
               "uncertainty": ["원곡 장비 미확인"], "basis": ["Wikipedia: 1991 Nirvana 곡"]}
        r = validate_recipe("guitar_rig", raw)
        self.assertEqual(r.uncertainty, ["원곡 장비 미확인"])
        self.assertEqual(r.basis, ["Wikipedia: 1991 Nirvana 곡"])

    def test_module_name_with_parenthesis_is_normalized(self):
        # 기존 레시피 표기 "Jump (JCM800 Amp Head)" 도 Jump 로 인식
        raw = {"signal_chain": [_block("Jump (JCM800 Amp Head)", [_p("Master", "8")])]}
        r = validate_recipe("guitar_rig", raw)
        self.assertEqual(r.status, "ready")
        self.assertEqual(r.accepted_chain[0]["module_name"], "Jump")

    def test_ratio_format_accepted(self):
        raw = {"signal_chain": [_block("Compressor", [_p("Ratio", "3.5:1")])]}
        r = validate_recipe("ableton", raw)
        self.assertEqual(r.status, "ready")

    def test_info_block_is_not_validated_as_param(self):
        raw = {"signal_chain": [_block("Program Selection (PC3)", [_p("Base Program", "#169 Lead Guitar")])]}
        r = validate_recipe("kurzweil", raw)
        self.assertEqual(r.rejected, [])
        self.assertEqual(r.status, "error")  # 채택된 파라미터가 없으므로 error (info 는 값을 만들지 않음)
        self.assertEqual(len(r.info_blocks), 1)

    def test_existing_fuzz_recipes_pass(self):
        """기존 gear_mapper 레시피는 화이트리스트에서 거부 없이 통과해야 한다.
        (모듈명 괄호 표기, Ratio 표기, PC3 프로그램 안내 블록 포함)"""
        mapper = GearMapper()
        for gear in GEARS:
            recipe = asdict(mapper.generate_fuzz_recipe(gear))
            r = validate_recipe(gear, recipe)
            self.assertEqual(r.rejected, [], f"{gear} 거부 항목: {r.rejected}")
            self.assertIn(r.status, ("ready",), gear)
            total = sum(len(b["parameters"]) for b in recipe["signal_chain"])
            accepted = sum(len(b["parameters"]) for b in r.accepted_chain)
            info = sum(len(b["parameters"]) for b in r.info_blocks)
            self.assertEqual(accepted + info, total, gear)


class WhitelistShapeTest(unittest.TestCase):
    def test_every_param_has_unit_and_source(self):
        for gear, modules in WHITELIST.items():
            for mname, mod in modules.items():
                for pname, rule in mod["params"].items():
                    self.assertIn("unit", rule, f"{gear}/{mname}/{pname}")
                    self.assertIn(rule["source"], ("spec", "recipe", "estimated"), f"{gear}/{mname}/{pname}")
                    if "enum" not in rule:
                        self.assertIn("min", rule, f"{gear}/{mname}/{pname}")
                        self.assertIn("max", rule, f"{gear}/{mname}/{pname}")

    def test_all_three_gears_present(self):
        self.assertEqual(set(WHITELIST.keys()), set(GEARS))


if __name__ == "__main__":
    unittest.main()
