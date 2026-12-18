"""AI 생성 레시피 검증기.

입력: AI가 만든 레시피 dict
  {
    "signal_chain": [
      {"module_name": "...", "parameters": [{"name": "...", "value": "...", "unit": "...", "purpose": "...", "tuning_tip": "..."}]}
    ],
    "uncertainty": [...],   # 선택
    "basis": [...],          # 선택
  }

출력: ValidationResult
  - accepted_chain: 화이트리스트를 통과한 블록/파라미터만 담긴 체인
  - rejected: 거부된 항목 목록 {module_name, param_name, value, reason}
  - status: "ready" (모두 통과), "partial" (일부 거부), "error" (통과 항목 없음)

규칙 (docs/GEAR_SPECS.md 와 gear_whitelist.py 기준)
- 모듈이 화이트리스트에 없으면 거부
- 파라미터가 화이트리스트에 없으면 거부
- 값이 비어 있거나 숫자로 해석되지 않으면 거부 (enum 파라미터는 목록 값만 허용)
- 범위(min~max)를 벗어나면 거부 (범위가 없는 파라미터는 통과시키되 source 를 함께 표시)
- 같은 모듈/파라미터가 두 번 나오면 첫 번째만 채택하고 두 번째는 거부
- 거부 항목이 있어도 나머지는 채택한다 (status = partial)
- 채택된 항목이 하나도 없으면 status = error (임의 값으로 채우지 않는다)
"""
import re
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from app.core.gear_whitelist import _table, get_module, get_param, is_info_block

_NUM_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(?:[a-zA-Z%/ ]*)\s*$")
_RATIO_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*:\s*1\s*$")  # 예: 3.5:1 -> 3.5
_PAREN_RE = re.compile(r"\s*\(.*\)\s*$")  # 예: "Skreamer (Overdrive)" -> "Skreamer"


def normalize_module_name(name: str) -> str:
    """AI 가 붙인 괄호 설명을 떼고 화이트리스트 이름으로 맞춘다. 예: 'Jump (JCM800 Amp Head)' -> 'Jump'."""
    return _PAREN_RE.sub("", str(name)).strip()


@dataclass
class Rejection:
    module_name: str
    param_name: str
    value: str
    reason: str  # not_in_whitelist | module_not_in_whitelist | empty | not_numeric | out_of_range | not_in_enum | duplicate


@dataclass
class ValidationResult:
    status: str                                   # ready | partial | error
    accepted_chain: List[Dict[str, Any]] = field(default_factory=list)
    rejected: List[Rejection] = field(default_factory=list)
    info_blocks: List[Dict[str, Any]] = field(default_factory=list)  # 설명형 블록 (검증 대상 아님)
    uncertainty: List[str] = field(default_factory=list)
    basis: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d


def _parse_number(value: str) -> Optional[float]:
    """'+14.5 dB', '85', '5.2kHz', '-2.0' 등에서 숫자만 꺼낸다. 실패하면 None."""
    r = _RATIO_RE.match(str(value))
    if r:
        return float(r.group(1))
    m = _NUM_RE.match(str(value))
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _check_param(gear: str, module_name: str, p: Dict[str, Any]) -> Optional[str]:
    """거부 사유를 돌려준다. 통과하면 None."""
    name = str(p.get("name", "")).strip()
    value = "" if p.get("value") is None else str(p.get("value")).strip()
    if not value:
        return "empty"
    rule = get_param(gear, module_name, name)
    if rule is None:
        return "not_in_whitelist"
    if "enum" in rule:
        if value not in rule["enum"]:
            return "not_in_enum"
        return None
    num = _parse_number(value)
    if num is None:
        return "not_numeric"
    lo, hi = rule.get("min"), rule.get("max")
    if lo is not None and hi is not None and not (lo <= num <= hi):
        return "out_of_range"
    return None


def validate_recipe(gear: str, raw: Dict[str, Any]) -> ValidationResult:
    """AI 레시피를 화이트리스트 기준으로 검증한다. 채택된 값만 accepted_chain 에 담는다."""
    if not _table(gear):
        return ValidationResult(status="error", rejected=[Rejection("", "", "", "gear_not_supported")])

    chain_in = raw.get("signal_chain") if isinstance(raw, dict) else None
    if not isinstance(chain_in, list) or not chain_in:
        return ValidationResult(status="error", rejected=[Rejection("", "", "", "no_signal_chain")])

    accepted: List[Dict[str, Any]] = []
    rejected: List[Rejection] = []
    info: List[Dict[str, Any]] = []
    seen = set()

    for idx, block in enumerate(chain_in, start=1):
        if not isinstance(block, dict):
            rejected.append(Rejection("", "", "", "invalid_block"))
            continue
        mname = normalize_module_name(block.get("module_name", ""))
        if is_info_block(gear, mname):
            # 프로그램 선택 등 설명형 블록: 파라미터 검증 대상이 아님. info 로만 남긴다.
            info.append({"module_name": mname, "parameters": [
                {"name": str(p.get("name", "")), "value": str(p.get("value", "")),
                 "purpose": str(p.get("purpose", "") or "")}
                for p in (block.get("parameters", []) or []) if isinstance(p, dict)
            ]})
            continue
        mrule = get_module(gear, mname)
        if mrule is None:
            for p in block.get("parameters", []) or []:
                rejected.append(Rejection(mname, str(p.get("name", "")), str(p.get("value", "")), "module_not_in_whitelist"))
            continue

        ok_params: List[Dict[str, Any]] = []
        for p in block.get("parameters", []) or []:
            if not isinstance(p, dict):
                rejected.append(Rejection(mname, "", "", "invalid_param"))
                continue
            pname = str(p.get("name", "")).strip()
            value = "" if p.get("value") is None else str(p.get("value")).strip()
            key = (mname, pname)
            if key in seen:
                rejected.append(Rejection(mname, pname, value, "duplicate"))
                continue
            reason = _check_param(gear, mname, p)
            if reason:
                rejected.append(Rejection(mname, pname, value, reason))
                continue
            seen.add(key)
            rule = get_param(gear, mname, pname)
            ok_params.append({
                "name": pname,
                "value": value,
                "unit": rule["unit"],
                "source": rule["source"],
                "purpose": str(p.get("purpose", "") or ""),
                "tuning_tip": str(p.get("tuning_tip", "") or ""),
            })

        if ok_params:
            accepted.append({
                "order": idx,
                "module_name": mname,
                "module_type": mrule["type"],
                "parameters": ok_params,
            })

    if not accepted:
        status = "error"
    elif rejected:
        status = "partial"
    else:
        status = "ready"

    uncertainty = [str(x) for x in (raw.get("uncertainty") or []) if str(x).strip()]
    basis = [str(x) for x in (raw.get("basis") or []) if str(x).strip()]
    return ValidationResult(
        status=status,
        accepted_chain=accepted,
        rejected=rejected,
        info_blocks=info,
        uncertainty=uncertainty,
        basis=basis,
    )
