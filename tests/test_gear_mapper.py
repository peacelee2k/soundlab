import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.gear_mapper import GearMapper, GearRecipe

class TestGearMapper(unittest.TestCase):
    def setUp(self):
        self.mapper = GearMapper()

    def test_guitar_rig_7_fuzz_recipe(self):
        recipe = self.mapper.generate_fuzz_recipe("guitar_rig")
        self.assertIsInstance(recipe, GearRecipe)
        self.assertIn("Guitar Rig 7", recipe.target_gear)
        
        # 체인 모듈 확인 (무료 버전 전용)
        modules = [b.module_name for b in recipe.signal_chain]
        self.assertIn("Noise Gate", modules)
        self.assertIn("Skreamer (Overdrive)", modules)
        self.assertIn("Jump (JCM800 Amp Head)", modules)
        self.assertIn("Matched Cabinet (4x12)", modules)
        self.assertIn("Studio Reverb", modules)

    def test_ableton_fuzz_recipe(self):
        recipe = self.mapper.generate_fuzz_recipe("ableton")
        self.assertIsInstance(recipe, GearRecipe)
        self.assertIn("Ableton Live 12 Lite", recipe.target_gear)
        
        modules = [b.module_name for b in recipe.signal_chain]
        self.assertIn("Saturator", modules)
        self.assertIn("Auto Filter", modules)
        self.assertIn("EQ Eight", modules)

    def test_kurzweil_fuzz_recipe(self):
        recipe = self.mapper.generate_fuzz_recipe("kurzweil")
        self.assertIsInstance(recipe, GearRecipe)
        self.assertIn("Kurzweil PC3", recipe.target_gear)
        
        modules = [b.module_name for b in recipe.signal_chain]
        self.assertIn("KDFX Distortion", modules)
        self.assertIn("Physical Sliders (실시간 컨트롤러)", modules)

    def test_feedback_tuning_too_harsh(self):
        base_recipe = self.mapper.generate_fuzz_recipe("guitar_rig")
        tuned = self.mapper.apply_feedback_tuning(base_recipe, "too_harsh")
        
        # Jump Treble이 4.5에서 3.2로 낮아졌는지 검증
        jump_block = next(b for b in tuned.signal_chain if "Jump" in b.module_name)
        treble_param = next(p for p in jump_block.parameters if p.name == "Treble")
        self.assertEqual(treble_param.value, "3.2")
        self.assertTrue(len(tuned.adjustment_notes) > 0)

    def test_feedback_tuning_lacks_sustain(self):
        base_recipe = self.mapper.generate_fuzz_recipe("ableton")
        tuned = self.mapper.apply_feedback_tuning(base_recipe, "lacks_sustain")
        
        # Saturator Drive가 +14.5에서 +18.0으로 증폭되었는지 검증
        sat_block = next(b for b in tuned.signal_chain if "Saturator" in b.module_name)
        drive_param = next(p for p in sat_block.parameters if p.name == "Drive")
        self.assertEqual(drive_param.value, "+18.0")

if __name__ == "__main__":
    unittest.main()
