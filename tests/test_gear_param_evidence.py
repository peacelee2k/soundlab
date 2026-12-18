"""장비 파라미터 근거 처리 고정 테스트 (무료, 모델 호출 없음).

공식 매뉴얼 Components Reference 발췌문(docs.native-instruments.com)을 입력으로 쓴다.
모델 응답 형태를 흉내 낸 초안을 normalize_research 에 넣고 근거 규칙을 검사한다.
- 출처 URL 이 있으면 verified, 없으면 estimated, 근거도 없으면 제외
- 범위(min/max)는 원문에 없으므로 null 이어야 한다
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.gear_research import normalize_research  # noqa: E402

MANUAL_URL = "https://docs.native-instruments.com/online-guides/guitar-rig-manual/en/components-reference.html"

# 공식 원문에 실제로 있는 설명만 근거 문장으로 사용한다
DRAFT = {
    "vendor": "Native Instruments",
    "model": "Guitar Rig 7 Player",
    "kind": "plugin",
    "modules": [
        {
            "name": "Skreamer",
            "type_label": "Distortion",
            "params": [
                {"name": "Drive", "unit": "", "min_value": None, "max_value": None,
                 "evidence_url": MANUAL_URL,
                 "evidence_note": "Drive: Adjusts the input level, or gain. Turning the control to the right increases the intensity of the distortion."},
                {"name": "Tone", "unit": "", "min_value": None, "max_value": None,
                 "evidence_url": MANUAL_URL,
                 "evidence_note": "Tone: Adjusts the frequency response."},
                {"name": "Bass", "unit": "", "min_value": None, "max_value": None,
                 "evidence_url": "", "evidence_note": "Bass: Adjusts the low-frequency response."},
                {"name": "Imaginary", "unit": "", "min_value": None, "max_value": None,
                 "evidence_url": "", "evidence_note": ""},
            ],
        },
        {
            "name": "Delay Man",
            "type_label": "Delay",
            "params": [
                {"name": "Feedback", "unit": "", "min_value": None, "max_value": None,
                 "evidence_url": MANUAL_URL,
                 "evidence_note": "Feedback: Adjusts the amount of feedback. Turning Feedback to the right increases the amount of delay repetitions."},
            ],
        },
    ],
}


class GearParamEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.draft, self.notes = normalize_research(DRAFT)
        self.params = {m["name"]: {p["name"]: p for p in m["params"]} for m in self.draft["modules"]}

    def test_verified_when_manual_url_present(self):
        self.assertEqual(self.params["Skreamer"]["Drive"]["evidence"], "verified")
        self.assertEqual(self.params["Skreamer"]["Drive"]["evidence_url"], MANUAL_URL)

    def test_estimated_when_note_without_url(self):
        # URL 없이 근거 문장만 있는 항목은 estimated 로 내려간다 (verified 주장 금지)
        p = self.params["Skreamer"]["Bass"]
        self.assertEqual(p["evidence"], "estimated")
        self.assertIsNone(p["evidence_url"])

    def test_param_without_any_evidence_is_dropped(self):
        self.assertNotIn("Imaginary", self.params["Skreamer"])
        self.assertTrue(any("Imaginary" in n for n in self.notes))

    def test_numeric_ranges_stay_null_when_manual_has_none(self):
        # 공식 원문에 숫자 범위가 없으므로 임의 값을 넣지 않는다 (원칙 6)
        for module in self.params.values():
            for p in module.values():
                self.assertIsNone(p["min_value"])
                self.assertIsNone(p["max_value"])

    def test_module_kept_when_at_least_one_param_has_evidence(self):
        self.assertIn("Skreamer", self.params)
        self.assertIn("Delay Man", self.params)


if __name__ == "__main__":
    unittest.main()
