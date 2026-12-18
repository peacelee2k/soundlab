"""장비 화이트리스트: AI 레시피가 쓸 수 있는 모듈, 파라미터, 단위, 범위의 단일 출처.

근거 구분
- source = "spec"       : docs/GEAR_SPECS.md 에 명시된 항목 (범위 포함)
- source = "recipe"     : docs/GEAR_SPECS.md 에는 이름만 있고, 기존 gear_mapper.py 레시피에서 쓰는 파라미터
- source = "estimated"  : 문서에 범위가 없고 단위 기본 범위(ranges.ESTIMATED)를 쓰는 항목

규칙
- 여기 없는 모듈이나 파라미터는 AI 레시피에서 거부한다 (recipe_validator).
- 여기 없는 장비 기능을 임의로 추가하지 않는다. 추가는 docs/GEAR_SPECS.md 근거가 있을 때만.
"""
from typing import Any, Dict, List, Optional

GEARS = ("guitar_rig", "ableton", "kurzweil")

# 장비 표시 이름 (화면/결과 표시용)
GEAR_LABELS = {
    "guitar_rig": "Native Instruments Guitar Rig 7 Player (무료)",
    "ableton": "Ableton Live 12 Lite",
    "kurzweil": "Kurzweil PC3",
}

# 모듈 허용 목록
# 키: 장비 -> 모듈명 -> {"type": 모듈 종류, "params": {파라미터명: 규칙}}
# 파라미터 규칙: {"unit": 단위, "min": 최소, "max": 최대, "source": 근거}
#   min/max 가 없으면 범위 검사를 하지 않고 "estimated" 로 표시한다.
#   enum 이 있으면 값이 목록 안에 있어야 한다.
WHITELIST: Dict[str, Dict[str, Dict[str, Any]]] = {
    "guitar_rig": {
        "Jump": {
            "type": "Amp (JCM800 Head)",
            "params": {
                "Pre-Amp / Gain": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Master": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Bass": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Mid": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Treble": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Presence": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Bright": {"unit": "switch", "enum": ["On", "Off"], "source": "spec"},
            },
        },
        "Skreamer": {
            "type": "Overdrive (TS-9 type)",
            "params": {
                "Drive": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Tone": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Bass": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Volume": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
            },
        },
        "Matched Cabinet": {
            "type": "Speaker Cabinet (4x12)",
            "params": {
                "Bass": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Treble": {"unit": "0~10", "min": 0, "max": 10, "source": "spec"},
                "Air": {"unit": "%", "min": 0, "max": 100, "source": "spec"},
            },
        },
        "Noise Gate": {
            "type": "Gate",
            "params": {
                "Threshold": {"unit": "dB", "min": -80, "max": 0, "source": "estimated"},
                "Release": {"unit": "ms", "min": 0, "max": 2000, "source": "estimated"},
            },
        },
        "Studio Reverb": {
            "type": "Reverb",
            "params": {
                "Mix (Dry/Wet)": {"unit": "%", "min": 0, "max": 100, "source": "recipe"},
                "Decay": {"unit": "s", "min": 0, "max": 10, "source": "estimated"},
            },
        },
        "Solid EQ": {
            "type": "EQ (4 band)",
            "params": {
                "Low Gain": {"unit": "dB", "min": -15, "max": 15, "source": "estimated"},
                "Low-Mid Gain": {"unit": "dB", "min": -15, "max": 15, "source": "estimated"},
                "High-Mid Gain": {"unit": "dB", "min": -15, "max": 15, "source": "estimated"},
                "High Gain": {"unit": "dB", "min": -15, "max": 15, "source": "estimated"},
            },
        },
    },
    "ableton": {
        "Saturator": {
            "type": "Saturation / Fuzz",
            "params": {
                "Drive": {"unit": "dB", "min": 0, "max": 36, "source": "spec"},
                "Curve Type": {"unit": "Mode", "enum": ["Analog Clip", "Soft Sine", "Sinoid Fold"], "source": "spec"},
                "Base": {"unit": "dB", "min": -24, "max": 24, "source": "recipe"},
                "Output": {"unit": "dB", "min": -36, "max": 0, "source": "recipe"},
            },
        },
        "Auto Filter": {
            "type": "Filter",
            "params": {
                "Filter Type": {"unit": "Mode", "enum": ["Lowpass (12dB)", "Lowpass", "Highpass", "Bandpass"], "source": "recipe"},
                "Frequency": {"unit": "kHz", "min": 0.02, "max": 20, "source": "estimated"},
                "Circuit Type": {"unit": "Mode", "enum": ["Clean", "OSR", "MS2", "SMP", "PRD"], "source": "spec"},
            },
        },
        "EQ Eight": {
            "type": "EQ (8 band)",
            "params": {
                "Band 1 (High Pass)": {"unit": "Hz", "min": 20, "max": 2000, "source": "recipe"},
                "Band 4 (Mid Peak)": {"unit": "dB", "min": -15, "max": 15, "source": "recipe"},
            },
        },
        "Compressor": {
            "type": "Dynamics",
            "params": {
                "Ratio": {"unit": "Ratio", "min": 1, "max": 20, "source": "estimated"},
                "Attack": {"unit": "ms", "min": 0, "max": 500, "source": "estimated"},
                "Release": {"unit": "ms", "min": 0, "max": 2000, "source": "estimated"},
            },
        },
        "Reverb": {
            "type": "Reverb",
            "params": {
                "Decay Time": {"unit": "s", "min": 0, "max": 20, "source": "estimated"},
                "Dry/Wet": {"unit": "%", "min": 0, "max": 100, "source": "recipe"},
            },
        },
        "Chorus-Ensemble": {
            "type": "Modulation",
            "params": {
                "Rate": {"unit": "Hz", "min": 0.01, "max": 20, "source": "estimated"},
                "Amount": {"unit": "%", "min": 0, "max": 100, "source": "estimated"},
            },
        },
    },
    "kurzweil": {
        "KDFX Distortion": {
            "type": "KDFX Insert FX",
            "params": {
                "Algorithm": {"unit": "Mode", "enum": ["Parametric Overdrive", "Subtle Dist", "Hard Dist"], "source": "spec"},
                "Drive": {"unit": "dB", "min": 20, "max": 35, "source": "spec"},
                "Treble Cut": {"unit": "kHz", "min": 0.5, "max": 20, "source": "recipe"},
            },
        },
        "Physical Sliders": {
            "type": "Hardware Controls",
            "params": {
                "Slider 1 (Fuzz Drive)": {"unit": "0~127", "min": 0, "max": 127, "source": "spec"},
                "Slider 2 (Tone Cut)": {"unit": "0~127", "min": 0, "max": 127, "source": "spec"},
                "Slider 3 (Mid Punch)": {"unit": "0~127", "min": 0, "max": 127, "source": "spec"},
                "Slider 4 (Reverb Mix)": {"unit": "0~127", "min": 0, "max": 127, "source": "spec"},
            },
        },
    },
}


# 설정 안내 블록 (모듈이 아니라 프로그램 선택/레이어 안내).
# docs/GEAR_SPECS.md 에 근거가 있는 것만 둔다. 파라미터 검증 대상이 아니며, 설명(info)으로만 표시한다.
INFO_BLOCKS: Dict[str, List[str]] = {
    "kurzweil": ["Program Selection"],  # GEAR_SPECS 3.1 Base Programs (#169, #174)
}


def is_info_block(gear: str, module_name: str) -> bool:
    return module_name in INFO_BLOCKS.get(gear, [])


def _table(gear: str) -> Dict[str, Dict[str, Any]]:
    """검증에 쓸 모듈 표. DB 공용 시드(gear_profiles, owner NULL)를 우선하고, DB 가 없으면 코드 상수를 쓴다.

    DB 장애로 검증이 멈추지 않도록 실패 시 WHITELIST 로 되돌아간다.
    """
    from app.config import settings
    if settings.READONLY:
        # 읽기 전용 데모: DB를 열지 않는다. 정적 허용 목록만 쓴다.
        return WHITELIST.get(gear, {})
    try:
        from app.db.gear_repo import to_whitelist

        table = to_whitelist(gear)
        if table:
            return table
    except Exception:
        pass
    return WHITELIST.get(gear, {})


def get_module(gear: str, module_name: str) -> Optional[Dict[str, Any]]:
    return _table(gear).get(module_name)


def get_param(gear: str, module_name: str, param_name: str) -> Optional[Dict[str, Any]]:
    mod = get_module(gear, module_name)
    if not mod:
        return None
    return mod["params"].get(param_name)


def allowed_summary(gear: str) -> List[str]:
    """프롬프트에 넣을 한 줄 요약 목록 (모듈: 파라미터(단위))."""
    lines = []
    for mname, mod in _table(gear).items():
        ps = ", ".join(f"{p}({r['unit']})" for p, r in mod["params"].items())
        lines.append(f"- {mname} [{mod['type']}]: {ps}")
    return lines
