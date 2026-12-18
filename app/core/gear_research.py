"""AI 장비 조사 (계획 문서 5.3, 4단계 3차).

흐름: 장비 이름 입력 -> AI 가 제조사/모델/모듈/파라미터 초안 작성 -> 여기서 근거 규칙으로 정리 -> 사용자 확인 후 저장(/api/gears)

원칙
- 이 모듈은 저장하지 않는다. 초안만 돌려준다.
- 근거가 없는 파라미터는 목록에서 뺀다 (계획 5.3 규칙 4: 확인 불가는 넣지 않음).
- 출처 URL이 있으면 verified 후보, 없으면 근거 문장이 있을 때만 estimated 로 둔다.
  출처 URL 이 없는데 verified 라고 주장하면 estimated 로 내린다.
- 범위가 없는 파라미터는 min/max 를 비워 두고 estimated 로 표시한다.
- 실제 LLM 호출은 recipe_generator._call_provider 를 쓰며, 테스트에서는 mock 한다.
"""
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

from app.core.recipe_generator import GenerationError, _call_provider, _extract_json

RESEARCH_MAX_TOKENS = 6000  # 추론 토큰이 본문을 잘라먹지 않도록 여유를 둔다

RESEARCH_SYSTEM_PROMPT = """당신은 음악 장비(DAW, 가상악기, 플러그인, 하드웨어)의 공식 사양을 정리하는 조사원입니다.
규칙:
- 확실하지 않은 파라미터 값(범위, 단위)은 추측하지 마십시오. 값은 비워 두십시오.
- 모듈과 파라미터 이름은 알고 있는 범위에서 반드시 목록으로 작성하십시오. 목록 전체를 비우지 마십시오.
- 각 파라미터에 근거 문장(evidence_note)을 적으십시오. 공식 매뉴얼이나 제조사 페이지를 알면 evidence_url 에도 적으십시오. 모르면 evidence_url 만 비워 두십시오.
- 모듈당 파라미터는 최대 12개만 적으십시오. 같은 설명이나 같은 파라미터를 반복하지 마십시오.
- 출력은 JSON 객체 하나만 작성하십시오.
JSON 형식:
{"vendor": "", "model": "", "version": "", "kind": "plugin|daw|hardware|instrument",
 "modules": [{"name": "", "type_label": "", "params": [
   {"name": "", "unit": "", "min_value": null, "max_value": null, "enum": null,
    "evidence_url": "", "evidence_note": ""}
 ]}]}"""


def _clean_text(v: Any, limit: int = 120) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:limit]


def _to_number(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_research_prompt(name: str) -> str:
    return f"다음 음악 장비의 제조사, 모델, 주요 모듈(이펙트, 앰프 등)과 파라미터를 조사하십시오.\n장비 이름: {name}"


def normalize_research(raw: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """AI 초안을 저장 가능한 형태로 정리한다. 반환: (초안, 제외/주의 사항 목록)."""
    notes: List[str] = []
    modules_out = []

    for m in raw.get("modules") or []:
        if not isinstance(m, dict):
            continue
        name = _clean_text(m.get("name"), 80)
        if not name:
            continue
        params_out = []
        for p in m.get("params") or []:
            if not isinstance(p, dict):
                continue
            pname = _clean_text(p.get("name"), 80)
            if not pname:
                continue
            url = _clean_text(p.get("evidence_url"), 500)
            note = _clean_text(p.get("evidence_note"), 500)
            enum = p.get("enum") if isinstance(p.get("enum"), list) and p.get("enum") else None
            lo, hi = _to_number(p.get("min_value")), _to_number(p.get("max_value"))

            if url:
                evidence = "verified"
            elif note:
                evidence = "estimated"
            else:
                notes.append(f"근거 없음, 제외: {name}/{pname}")
                continue

            if evidence == "verified" and not url.lower().startswith(("http://", "https://")):
                # 형식이 맞지 않는 URL 은 verified 로 인정하지 않는다
                evidence = "estimated"
                notes.append(f"출처 URL 형식 오류, 추정으로 낮춤: {name}/{pname}")

            params_out.append({
                "name": pname,
                "unit": _clean_text(p.get("unit"), 40),
                "min_value": lo,
                "max_value": hi,
                "enum": [_clean_text(e, 40) for e in enum] if enum else None,
                "evidence": evidence,
                "evidence_url": url if evidence == "verified" else None,
                "evidence_note": note or None,
            })

        if params_out:
            modules_out.append({
                "name": name,
                "type_label": _clean_text(m.get("type_label"), 80),
                "params": params_out,
            })
        else:
            notes.append(f"파라미터가 없어 모듈 제외: {name}")

    kind = _clean_text(raw.get("kind"), 20).lower()
    if kind not in ("plugin", "daw", "hardware", "instrument"):
        kind = "plugin"

    draft = {
        "vendor": _clean_text(raw.get("vendor"), 80),
        "model": _clean_text(raw.get("model"), 80),
        "version": _clean_text(raw.get("version"), 40),
        "kind": kind,
        "modules": modules_out,
    }
    if not modules_out:
        notes.append("조사 결과에서 저장 가능한 모듈을 찾지 못했습니다. 직접 입력하거나 다른 이름으로 다시 조사하십시오.")
    return draft, notes


def verify_evidence_urls(draft: Dict[str, Any], fetch=None) -> Tuple[Dict[str, Any], List[str]]:
    """verified 로 표시된 파라미터의 근거 URL을 실제로 열어, 파라미터 이름이 페이지 본문에 있는지 확인한다.

    - 페이지를 열 수 없거나(4xx/5xx/네트워크) 이름이 본문에 없으면 estimated 로 낮추고 URL 을 비운다.
    - 같은 URL 은 한 번만 가져온다.
    - fetch(url) -> 본문 문자열 또는 None. 테스트에서는 가짜 fetch 를 넣는다.
    """
    if fetch is None:
        fetch = _fetch_text
    cache: Dict[str, Optional[str]] = {}
    notes: List[str] = []
    for m in draft.get("modules", []):
        for p in m.get("params", []):
            if p.get("evidence") != "verified":
                continue
            url = p.get("evidence_url") or ""
            if url not in cache:
                cache[url] = fetch(url)
            body = cache[url]
            if body is None:
                p["evidence"], p["evidence_url"] = "estimated", None
                notes.append(f"근거 페이지를 열 수 없어 추정으로 낮춤: {m['name']}/{p['name']}")
            elif p["name"].lower() not in body.lower():
                p["evidence"], p["evidence_url"] = "estimated", None
                notes.append(f"근거 페이지에 파라미터 이름이 없어 추정으로 낮춤: {m['name']}/{p['name']}")
    return draft, notes


def _fetch_text(url: str) -> Optional[str]:
    """공개 페이지 본문을 가져온다. 실패(차단, 4xx/5xx, 네트워크)는 None. 재시도하지 않는다."""
    import urllib.request
    import urllib.error
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SoundCraftMusicApp/1.0 (music-analysis-mvp@local)"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read(2_000_000)
        return raw.decode("utf-8", errors="ignore")
    except (urllib.error.URLError, OSError, ValueError):
        return None


def _salvage_json(text: str) -> Optional[Dict[str, Any]]:
    """잘린 JSON 에서 완전히 닫힌 모듈 객체만 골라 살린다. 살릴 게 없으면 None."""
    if not text:
        return None
    head = re.search(r'"modules"\s*:\s*\[', text)
    if not head:
        return None
    # 상위 필드(vendor, model, kind 등)는 정규식으로 따로 뽑는다
    top = {}
    for key in ("vendor", "model", "version", "kind"):
        m = re.search(rf'"{key}"\s*:\s*"([^"]*)"', text[: head.start()])
        if m:
            top[key] = m.group(1)
    modules = []
    decoder = json.JSONDecoder()
    pos = head.end()
    while True:
        # 다음 모듈 객체 시작 위치 찾기
        m = re.search(r"\{", text[pos:])
        if not m:
            break
        start = pos + m.start()
        try:
            obj, end = decoder.raw_decode(text, start)
        except ValueError:
            break  # 여기서부터 잘림
        if isinstance(obj, dict) and "params" in obj:
            modules.append(obj)
        pos = end
    if not modules:
        return None
    top["modules"] = modules
    return top


def research_gear(name: str, provider: str, api_key: Optional[str], timeout: float = 60.0, fetch=None) -> Dict[str, Any]:
    """AI 로 장비를 조사해 저장 전 초안을 돌려준다. 저장하지 않는다."""
    if not name or not name.strip():
        raise GenerationError("empty_name", "장비 이름을 입력하십시오.")

    text = _call_provider(provider, api_key, build_research_prompt(name.strip()), timeout,
                          system_prompt=RESEARCH_SYSTEM_PROMPT, max_tokens=RESEARCH_MAX_TOKENS)
    # 원인 확인용: 모델 원본 응답 앞부분을 로그에 남긴다 (키 값은 포함되지 않음)
    logger.info("gear research raw response (provider=%s, len=%d): %s", provider, len(text or ""), (text or "")[:2000])
    try:
        raw = _extract_json(text)
    except GenerationError:
        # 출력 상한에 걸려 JSON 이 잘린 경우: 끝까지 닫힌 모듈들만 살린다
        raw = _salvage_json(text)
        if raw is None:
            raise
        logger.warning("gear research JSON truncated; salvaged %d modules", len(raw.get("modules") or []))
    draft, notes = normalize_research(raw)
    draft, url_notes = verify_evidence_urls(draft, fetch=fetch)
    notes.extend(url_notes)
    # 모델이 스스로 적은 불확실성/근거 메모는 버리지 않고 주의 사항으로 전달한다
    for key in ("uncertainty",):
        for line in raw.get(key) or []:
            text_line = _clean_text(line, 300)
            if text_line:
                notes.append(text_line)
    return {"draft": draft, "notes": notes, "provider": provider}


__all__ = ["research_gear", "normalize_research", "build_research_prompt", "RESEARCH_SYSTEM_PROMPT"]
