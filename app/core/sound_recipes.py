"""대표 사운드별 장비 레시피 템플릿.

원칙
- 사운드마다 장비(Guitar Rig / Ableton / Kurzweil) 체인의 파라미터 값을 이 파일에 직접 적는다.
- 값이 아직 지정되지 않은 사운드는 `status = "unset"` 으로 두고, 화면에는 "값 미지정"으로 표시한다.
- 값은 근거 등급으로 구분한다 (2026-12-18 승인, 원칙 6 변경):
  - `verified`: 공식 자료로 확인된 값. 출처 URL 필수.
  - `estimated`: 추정 값. 근거 문장 필수. 화면에 추정임을 표시한다.
  - 근거가 없으면 값을 만들지 않고 `unset`으로 둔다.
- 값을 채우는 방법: `SOUND_TEMPLATES[sound_id]["gears"][gear]` 에 `chain` 목록을 넣으면 된다.

chain 형식 (GearMapper 의 ChainBlock 과 같은 구조)
    [
        {
            "order": 1,
            "module_name": "Noise Gate",
            "module_type": "Dynamics / Utility",
            "parameters": [
                {"name": "Threshold", "value": "-48", "unit": "dB",
                 "purpose": "...", "tuning_tip": "..."},
            ],
        },
        ...
    ]

fuzz_chorus_guitar 는 기존 GearMapper 함수를 그대로 쓰므로 여기서 다루지 않는다.
"""
from typing import Any, Dict, List

GEARS = ("guitar_rig", "ableton", "kurzweil")

# sound_id -> 사운드 메타데이터와 장비별 체인
# 기본 상태는 모든 장비가 unset (체인 없음). 사용자가 값을 제공하면 여기에 채운다.
SOUND_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "verse_clean_chorus_guitar": {
        "sound_name": "verse 아르페지오 클린 코러스 기타 (Clean Chorus Guitar)",
        "gears": {g: {"status": "unset", "chain": []} for g in GEARS},
    },
    "signature_synth_bassline": {
        "sound_name": "시그니처 드라이빙 신스/일렉트릭 베이스라인 (Driving Bassline)",
        "gears": {g: {"status": "unset", "chain": []} for g in GEARS},
    },
    "muted_funk_guitar": {
        "sound_name": "뮤트 펑크 기타 찹 (Muted Funk Guitar Chank)",
        "gears": {g: {"status": "unset", "chain": []} for g in GEARS},
    },
    "synth_lead_riff": {
        "sound_name": "메인 신스 브라스 리드 (Main Synth Brass Lead)",
        "gears": {g: {"status": "unset", "chain": []} for g in GEARS},
    },
    "main_melody_instrument": {
        "sound_name": "메인 테마 악기 (Main Theme Instrument)",
        "gears": {g: {"status": "unset", "chain": []} for g in GEARS},
    },
}


def get_template(sound_id: str, gear: str) -> Dict[str, Any]:
    """사운드와 장비의 템플릿을 돌려준다. 없으면 status = 'unknown'."""
    tmpl = SOUND_TEMPLATES.get(sound_id)
    if tmpl is None:
        return {"status": "unknown", "chain": [], "sound_name": ""}
    g = tmpl["gears"].get(gear, {"status": "unset", "chain": []})
    return {"status": g["status"], "chain": g["chain"], "sound_name": tmpl["sound_name"]}


FUZZ_SOUND_ID = "fuzz_chorus_guitar"  # 기존 GearMapper 함수로 완성된 사운드


def list_sounds() -> List[Dict[str, Any]]:
    """화면에 보여 줄 사운드 목록과 장비별 지정 상태 (Fuzz 사운드는 항상 ready)."""
    out = [{
        "sound_id": FUZZ_SOUND_ID,
        "sound_name": "너바나 스타일 코러스 퍼즈 기타 (Fuzz Rhythm Guitar)",
        "gears": {g: "ready" for g in GEARS},
    }]
    for sid, tmpl in SOUND_TEMPLATES.items():
        out.append({
            "sound_id": sid,
            "sound_name": tmpl["sound_name"],
            "gears": {g: tmpl["gears"][g]["status"] for g in GEARS},
        })
    return out
