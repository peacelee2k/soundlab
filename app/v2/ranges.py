"""장비별 노브 범위 규칙.

근거: docs/GEAR_SPECS.md 의 명시 범위.
  - Guitar Rig 계열 노브(0~10), Air/Mix(0~100%)
  - Kurzweil 물리 슬라이더(0~127)
  - Ableton Saturator Drive(0~36 dB), Auto Filter Drive(0~24 dB)
문서에 범위가 없는 단위(dB, ms, s, Hz, kHz, Ratio 등)는 기본값을 기준으로 한 임시 범위를 쓰고,
그 사실(source = "estimated")을 함께 돌려준다. 화면은 이 값을 보고 "추정 범위"라고 표시한다.
"""
from typing import Any, Dict, Optional

# 장비 + 단위 -> (min, max, step, source)
SPEC_RANGES = {
    ("guitar_rig", "0~10"): (0.0, 10.0, 0.1, "spec"),
    ("guitar_rig", "%"): (0.0, 100.0, 1.0, "spec"),
    # ableton dB 는 문서에 Saturator Drive(0~36)만 있어 사양 기준으로 쓰지 않는다 -> 추정 범위
    ("ableton", "%"): (0.0, 100.0, 1.0, "spec"),
    ("kurzweil", "0~127"): (0.0, 127.0, 1.0, "spec"),
}

# 문서에 근거가 없는 단위의 임시 범위 (min, max, step)
ESTIMATED = {
    "dB": (-60.0, 30.0, 0.5),
    "ms": (0.0, 2000.0, 1.0),
    "s": (0.0, 10.0, 0.05),
    "Hz": (20.0, 20000.0, 1.0),
    "kHz": (0.5, 20.0, 0.1),
}


# 파라미터 이름 단위 사양 (단위만으로 구분이 안 되는 경우)
SPEC_BY_PARAM = {
    ("ableton", "Saturator/Drive"): (0.0, 36.0, 0.5, "spec"),
}


def range_for(gear: str, unit: str, base: float, module_name: str = "", param_name: str = "") -> Dict[str, Any]:
    """장비와 단위에 맞는 노브 범위를 돌려준다. 근거가 없으면 기본값 기준 추정 범위."""
    key = (gear, unit)
    pkey = (gear, f"{module_name}/{param_name}")
    if pkey in SPEC_BY_PARAM:
        lo, hi, step, source = SPEC_BY_PARAM[pkey]
        lo = min(lo, base)
        hi = max(hi, base)
        if lo != SPEC_BY_PARAM[pkey][0] or hi != SPEC_BY_PARAM[pkey][1]:
            source = "spec+widened"
        return {"min": lo, "max": hi, "step": step, "source": source}
    if key in SPEC_RANGES:
        lo, hi, step, source = SPEC_RANGES[key]
        # 명시 범위라도 기본값이 벗어나면 기본값이 들어가도록 넓힌다 (예: Ableton 음수 Base 값)
        lo = min(lo, base)
        hi = max(hi, base)
        if lo != SPEC_RANGES[key][0] or hi != SPEC_RANGES[key][1]:
            source = "spec+widened"
        return {"min": lo, "max": hi, "step": step, "source": source}

    if unit in ESTIMATED:
        lo, hi, step = ESTIMATED[unit]
        # 기본값이 범위를 벗어나면 범위를 넓힌다 (기본값은 항상 노브 안에 있어야 함)
        lo = min(lo, base)
        hi = max(hi, base)
        return {"min": lo, "max": hi, "step": step, "source": "estimated"}

    # 단위 없음/알 수 없음: 기본값 중심 대략 범위
    span = max(abs(base), 1.0) * 2
    return {"min": base - span, "max": base + span, "step": max(span / 200, 0.01), "source": "estimated"}


def is_numeric_unit(unit: str) -> bool:
    return unit in ("0~10", "%", "0~127", "dB", "ms", "s", "Hz", "kHz", "Ratio")
