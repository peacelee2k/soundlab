"""AI 사운드 레시피 생성기.

목표: 사용자가 원하는 사운드(설명 또는 대표 사운드)를 보유 장비로 구현할 **추천 시작값**을 AI가 제안한다.

원칙
- 원곡이 실제로 쓴 장비나 설정을 단정하지 않는다. 결과는 "유사 사운드를 위한 추천 시작값"이다.
- AI 응답은 반드시 recipe_validator 를 통과해야 한다. 통과하지 않은 값은 표시하지 않는다.
- AI 호출이 실패하면 임의 값을 만들지 않고 status = "error" 와 사유를 반환한다.

프로바이더 호출은 analyzer.py 와 같은 엔드포인트/설정(app.config.settings)을 쓰되,
실패 사유를 돌려주도록 별도 계층으로 둔다 (analyzer 의 _call_* 는 예외를 삼켜 사유가 없다).
"""
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import requests

from app.config import settings
from app.core.gear_whitelist import GEAR_LABELS, allowed_summary, INFO_BLOCKS
from app.core.recipe_validator import validate_recipe

RECIPE_SYSTEM_PROMPT = """당신은 음향 엔지니어이며, 사용자의 보유 장비로 목표 사운드를 근접하게 재현하는 설정값을 제안합니다.

[절대 규칙]
1. 원곡이 실제로 사용한 장비나 설정을 단정하지 마십시오. 당신의 제안은 "유사 사운드를 위한 추천 시작값"입니다.
2. 아래 [허용 모듈과 파라미터] 목록에 있는 모듈명과 파라미터명만 사용하십시오. 목록에 없는 이름은 쓰지 마십시오.
3. 각 값은 단위와 범위 안에 있어야 합니다. 숫자 값은 숫자 문자열로, 모드 값은 목록에 있는 그대로 쓰십시오.
4. 근거가 부족한 항목은 uncertainty 에 적고, 그 이유를 밝히십시오. 근거 없이 확실한 것처럼 쓰지 마십시오.
5. 응답은 JSON 객체 하나만 출력하십시오. 마크다운이나 설명 문장은 쓰지 마십시오.

[출력 JSON 형식]
{
  "signal_chain": [
    {
      "module_name": "허용 목록의 모듈명",
      "parameters": [
        {"name": "허용 목록의 파라미터명", "value": "값", "purpose": "이 설정이 하는 일", "tuning_tip": "조정 방법"}
      ]
    }
  ],
  "uncertainty": ["불확실한 점"],
  "basis": ["이 제안의 근거 (사운드 특징, 공식 자료 등)"]
}
"""


@dataclass
class GenerationResult:
    status: str                                  # ready | partial | error
    kind: str = "ai_suggestion"                  # 항상 ai_suggestion (원곡 설정 아님)
    label: str = "유사 사운드를 위한 추천 시작값 (원곡에서 실제로 쓰인 설정이 아닙니다)"
    gear: str = ""
    gear_label: str = ""
    provider: str = ""
    recipe: Optional[Dict[str, Any]] = None      # 검증 통과 체인만
    info_blocks: List[Dict[str, Any]] = field(default_factory=list)
    rejected: List[Dict[str, Any]] = field(default_factory=list)
    uncertainty: List[str] = field(default_factory=list)
    basis: List[str] = field(default_factory=list)
    error: Optional[Dict[str, str]] = None       # 실패 시 {"code": ..., "message": ...}
    notice: Optional[str] = None                 # 부분 성공 시 안내 (실패 아님)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class GenerationError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def build_prompt(gear: str, description: str, facts: Optional[List[str]] = None) -> str:
    """사용자 설명과 (있으면) 원곡 팩트를 묶어 프롬프트를 만든다."""
    label = GEAR_LABELS.get(gear, gear)
    allowed = "\n".join(allowed_summary(gear))
    info = ", ".join(INFO_BLOCKS.get(gear, [])) or "없음"
    facts_text = "\n".join(f"- {f}" for f in (facts or [])) or "(공식 자료 없음 - 설명만으로 제안하며 불확실성을 명시하십시오)"
    return f"""[사용자 보유 장비]
{label}

[목표 사운드 설명]
{description.strip()}

[원곡 관련 공식 자료 (확인된 사실만)]
{facts_text}

[허용 모듈과 파라미터]
{allowed}

[설명형 블록 (파라미터 아님, 설명으로만 쓸 수 있음)]
{info}

위 조건에 맞는 추천 시작값 레시피를 JSON 으로 작성하십시오."""


def _extract_json(text: str) -> Dict[str, Any]:
    """응답에서 JSON 객체를 꺼낸다. 실패하면 GenerationError."""
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        m = re.search(r"\{.*\}", text or "", re.DOTALL)
        if not m:
            raise GenerationError("invalid_json", "AI 응답에서 JSON 을 찾지 못했습니다.")
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            raise GenerationError("invalid_json", "AI 응답 JSON 을 해석하지 못했습니다.")
    if not isinstance(data, dict):
        raise GenerationError("invalid_json", "AI 응답이 JSON 객체가 아닙니다.")
    return data


def _call_provider(provider: str, api_key: Optional[str], prompt: str, timeout: float,
                   system_prompt: Optional[str] = None, max_tokens: Optional[int] = None) -> str:
    """프로바이더를 호출하고 응답 본문 텍스트를 돌려준다. 실패는 GenerationError 로 올린다."""
    system = system_prompt or RECIPE_SYSTEM_PROMPT
    if not api_key:
        raise GenerationError("no_api_key", f"{provider} API 키가 설정되지 않았습니다. .env 를 확인하십시오.")

    try:
        if provider == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent?key={api_key}"
            payload = {
                "contents": [{"parts": [{"text": f"{system}\n\n{prompt}"}]}],
                "generationConfig": {"response_mime_type": "application/json", "temperature": 0.2},
            }
            resp = requests.post(url, json=payload, timeout=timeout)
            _raise_for_status(resp, provider)
            return resp.json()["candidates"][0]["content"]["parts"][0]["text"]

        if provider == "openai":
            url = "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": "gpt-4o",
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            _raise_for_status(resp, provider)
            return resp.json()["choices"][0]["message"]["content"]

        if provider == "pickle":
            url = f"{settings.PICKLE_BASE_URL.rstrip('/')}/chat/completions"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": settings.PICKLE_MODEL,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            }
            # 추론 토큰이 출력 예산을 잡아먹어 JSON 본문이 잘리는 경우가 있어, 호출 측이 상한을 줄 수 있게 한다
            if max_tokens:
                payload["max_tokens"] = max_tokens
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            _raise_for_status(resp, provider)
            return resp.json()["choices"][0]["message"]["content"]

        if provider == "anthropic":
            url = "https://api.anthropic.com/v1/messages"
            headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
            payload = {
                "model": "claude-3-5-sonnet-20241022",
                "max_tokens": 3000,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            _raise_for_status(resp, provider)
            return resp.json()["content"][0]["text"]
    except requests.Timeout:
        raise GenerationError("timeout", f"{provider} 응답 시간이 초과되었습니다.")
    except requests.RequestException as e:
        raise GenerationError("network", f"{provider} 네트워크 오류: {type(e).__name__}")
    except (KeyError, IndexError, TypeError, ValueError):
        raise GenerationError("bad_response", f"{provider} 응답 형식이 예상과 다릅니다.")

    raise GenerationError("unsupported_provider", f"지원하지 않는 AI 프로바이더입니다: {provider}")


def _raise_for_status(resp: requests.Response, provider: str) -> None:
    if resp.status_code == 200:
        return
    if resp.status_code in (401, 403):
        raise GenerationError("auth", f"{provider} 인증에 실패했습니다 (HTTP {resp.status_code}). 키를 확인하십시오.")
    if resp.status_code == 429:
        raise GenerationError("rate_limit", f"{provider} 사용량 한도에 도달했습니다 (HTTP 429).")
    raise GenerationError("http_error", f"{provider} 요청이 실패했습니다 (HTTP {resp.status_code}).")


def _api_key_for(provider: str) -> Optional[str]:
    return {
        "gemini": settings.GEMINI_API_KEY,
        "openai": settings.OPENAI_API_KEY,
        "anthropic": settings.ANTHROPIC_API_KEY,
        "pickle": settings.PICKLE_API_KEY,
    }.get(provider)


class RecipeGenerator:
    """AI 추천 레시피를 만들고 화이트리스트로 검증한다."""

    def __init__(self, provider: Optional[str] = None, api_key: Optional[str] = None, timeout: float = 90.0):
        self.provider = (provider or settings.DEFAULT_PROVIDER).lower()
        self.api_key = api_key if api_key is not None else _api_key_for(self.provider)
        self.timeout = timeout

    def generate(self, gear: str, description: str, facts: Optional[List[str]] = None,
                 _call=None) -> GenerationResult:
        """_call: 테스트용 주입점 (provider, api_key, prompt, timeout) -> str. 기본값은 실제 호출."""
        base = GenerationResult(status="error", gear=gear, gear_label=GEAR_LABELS.get(gear, gear), provider=self.provider)

        if gear not in GEAR_LABELS:
            base.error = {"code": "gear_not_supported", "message": f"지원하지 않는 장비입니다: {gear}"}
            return base
        if not description or not description.strip():
            base.error = {"code": "empty_description", "message": "사운드 설명을 입력하십시오."}
            return base

        prompt = build_prompt(gear, description, facts)
        call = _call or _call_provider
        try:
            text = call(self.provider, self.api_key, prompt, self.timeout)
            raw = _extract_json(text)
        except GenerationError as e:
            base.error = {"code": e.code, "message": e.message}
            return base

        verdict = validate_recipe(gear, raw)
        base.rejected = [asdict(r) for r in verdict.rejected]
        base.uncertainty = verdict.uncertainty
        base.basis = verdict.basis
        base.info_blocks = verdict.info_blocks

        if verdict.status == "error" or not verdict.accepted_chain:
            # 검증을 통과한 값이 없으면 레시피를 만들지 않는다
            base.status = "error"
            base.error = {"code": "no_valid_parameters",
                          "message": "AI 가 제안한 값이 허용 목록과 범위 검증을 통과하지 못했습니다. 다시 생성해 보십시오."}
            return base

        base.status = verdict.status  # ready | partial
        base.recipe = {"target_gear": GEAR_LABELS.get(gear, gear), "signal_chain": verdict.accepted_chain}
        if verdict.status == "partial":
            # 부분 거부는 실패가 아니므로 error 가 아니라 notice 로 알린다
            base.notice = f"일부 항목({len(verdict.rejected)}개)은 허용 목록에 없거나 범위를 벗어나 제외되었습니다."
        return base
