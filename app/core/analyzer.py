import json
import logging
import os
import re
import time
from datetime import datetime
from typing import Dict, Any, Optional, List
import requests

logger = logging.getLogger(__name__)

PICKLE_ANALYSIS_TIMEOUT = 60
GEMINI_TIMEOUT_SECONDS = 90
PICKLE_ANALYSIS_MAX_TOKENS = 8000


class AnalysisError(Exception):
    """AI 분석에 실패했을 때. 메시지는 사용자에게 그대로 보여 줄 수 있다."""

_STATUS_MAP = {"fact": "FACT", "inferred": "INFERRED", "estimated": "INFERRED", "unverified": "UNVERIFIED"}


def _text(value: Any, fallback: str = "") -> str:
    """모델이 null, 숫자, 리스트, dict로 준 값을 문자열로 바꾼다."""
    if value is None:
        return fallback
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, list):
        parts = [_text(v) for v in value]
        joined = ", ".join(p for p in parts if p)
        return joined or fallback
    if isinstance(value, dict):
        for key in ("content", "value", "name", "text", "description"):
            if key in value and value[key] is not None:
                extracted = _text(value[key])
                if extracted:
                    return extracted
        parts = [f"{k}: {_text(v)}" for k, v in value.items() if _text(v)]
        return ", ".join(parts) or fallback
    text = str(value).strip()
    return text or fallback


def _section(raw_json: Dict[str, Any], name: str, model) -> Dict[str, Any]:
    """섹션의 필수 항목을 모두 채운다. 빠진 항목이나 내용 없는 항목은 UNVERIFIED 빈 값으로 둔다."""
    section = raw_json.get(name) if isinstance(raw_json, dict) else None
    if not isinstance(section, dict):
        section = {}
    out: Dict[str, Any] = {}
    for field in model.model_fields:
        item = section.get(field)
        if isinstance(item, str):
            item = {"status": "fact", "content": item}
        elif isinstance(item, (int, float, list)):
            item = {"status": "estimated", "content": _text(item)}
        elif not isinstance(item, dict):
            item = {}
        status = _STATUS_MAP.get(_text(item.get("status")).lower(), "UNVERIFIED")
        content = _text(item.get("content"))
        if not content:
            status, content = "UNVERIFIED", ""
        out[field] = {
            "status": status,
            "content": content,
            "source": _text(item.get("source")) or None,
            "confidence": _text(item.get("confidence"), "보통"),
            "details": _text(item.get("details")) or None,
        }
    return out

from app.config import settings
from app.core.collector import TrackContext, CollectedFact
from app.core.models import (
    MusicAnalysisResult,
    HarmonyAnalysis,
    RhythmAnalysis,
    InstrumentsAnalysis,
    SoundAnalysis,
    ProductionAnalysis,
    AnalysisItem,
    EvidenceStatus,
    KeySound,
)

ANALYSIS_SYSTEM_PROMPT = """당신은 음악 프로덕션, 음향 공학, 음악 이론 전문 분석관입니다.
주어진 곡의 음악 분석 영역(화성, 리듬, 악기 구성, 사운드 질감, 프로덕션)과 대표 사운드를 모든 항목에 대해 채우십시오.

[작성 원칙]
1. 모든 항목을 빈칸 없이 채운다. 확실하지 않은 값도 음악적으로 가장 타당한 AI 추정으로 적는다.
2. 각 항목의 status 는 항상 "estimated" 로 적는다. 자료에서 직접 확인된 사실(예: 발매일, 공식 크레딧)만 "fact" 로 적는다.
3. 각 항목 confidence 에는 확신 정도를 "높음", "중간", "낮음" 중 하나로 적는다.
4. 대표 사운드: 곡의 정체성을 대표하는 사운드 1~2개(예: 퍼즈 기타, 신스 리프, 신스 베이스 등)를 상세히 분리 식별하고 key_sounds 에 담는다.
5. 출력 형식: 반드시 아래 JSON 키 구조에 맞춘 유효한 JSON 객체만 반환한다. 마크다운 백틱 없이 순수 JSON만 반환한다.

[JSON 출력 구조]
{
  "track_title": "곡명",
  "artist": "아티스트",
  "release_year": "발매 연도",
  "genre": "장르",
  "harmony": {
    "key": {"status": "estimated", "content": "...", "confidence": "높음", "details": "..."},
    "progression": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."},
    "characteristics": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."}
  },
  "rhythm": {
    "bpm": {"status": "estimated", "content": "...", "confidence": "높음", "details": "..."},
    "time_signature": {"status": "estimated", "content": "...", "confidence": "높음", "details": "..."},
    "groove_style": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."}
  },
  "instruments": {
    "primary_instruments": {"status": "estimated", "content": "...", "confidence": "높음", "details": "..."},
    "layering": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."},
    "vocal_style": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."}
  },
  "sound": {
    "tonal_balance": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."},
    "saturation_distortion": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."},
    "spatial_reverb_delay": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."}
  },
  "production": {
    "mix_balance": {"status": "estimated", "content": "...", "confidence": "중간", "details": "..."},
    "producer_engineer": {"status": "fact", "content": "...", "confidence": "높음", "source": "...", "details": "..."},
    "recording_gear_studio": {"status": "estimated", "content": "...", "confidence": "낮음", "details": "..."}
  },
  "key_sounds": [
    {
      "sound_id": "fuzz_guitar",
      "name": "대표 사운드 이름",
      "instrument_type": "Guitar",
      "role_in_mix": "곡 내 역할",
      "tonal_characteristics": "음색 및 질감 특성",
      "playing_technique": "연주 기법",
      "effects_applied": ["Fuzz", "Chorus"]
    }
  ],
  "key_sound_notes": []
}
"""

def generate_analysis_prompt(ctx: TrackContext) -> str:
    """곡 이름과 아티스트만으로 한 번에 분석을 요청한다. 수집 자료는 있으면 참고용으로만 붙인다."""
    facts_str = "\n".join([f"- [{f.category}] {f.field}: {f.value} (출처: {f.source_name})" for f in ctx.facts])
    snippets_str = "\n\n".join(ctx.article_snippets[:3])

    return f"""다음 곡을 분석하여 지정된 JSON 구조로 작성해 주십시오.

[곡 기본 정보]
- 곡명: {ctx.official_title}
- 아티스트: {ctx.official_artist}
- 발매일: {ctx.release_date or '미상'}
- 장르: {', '.join(ctx.genres) if ctx.genres else '미상'}

[참고 자료(있는 경우만)]
{facts_str if facts_str else '(없음)'}

[참고 발췌문(있는 경우만)]
{snippets_str if snippets_str else '(없음)'}
"""

class MusicAnalyzer:
    """LLM 및 팩트 데이터 결합 음악 분석 엔진"""

    def __init__(self, api_key: Optional[str] = None, provider: Optional[str] = None):
        self.provider = (provider or settings.DEFAULT_PROVIDER).lower()
        self.api_key = api_key or getattr(settings, f"{self.provider.upper()}_API_KEY", None)
        # pickle: 설정 키는 PICKLE_API_KEY 로 정의되어 있으므로 getattr 로 그대로 조회됨

    def _call_gemini(self, prompt: str) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent?key={self.api_key}"
        payload = {
            "contents": [{"parts": [{"text": f"{ANALYSIS_SYSTEM_PROMPT}\n\n{prompt}"}]}],
            "generationConfig": {
                "response_mime_type": "application/json",
                "temperature": 0.2
            }
        }
        try:
            resp = requests.post(url, json=payload, timeout=GEMINI_TIMEOUT_SECONDS)
        except requests.exceptions.Timeout as e:
            raise AnalysisError(
                f"Gemini 응답 시간 초과({GEMINI_TIMEOUT_SECONDS}초). 잠시 후 다시 시도해 주세요."
            ) from e
        except Exception as e:
            raise AnalysisError(f"Gemini 연결 실패 ({type(e).__name__}).") from e
        if resp.status_code != 200:
            # 실패 사유를 버리지 않는다 (모델명 오류, 키 오류, 한도 초과 등을 구분하기 위해)
            raise AnalysisError(f"Gemini 응답 오류 (HTTP {resp.status_code}).")
        try:
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except (KeyError, IndexError, ValueError) as e:
            raise AnalysisError(f"Gemini 응답 형식이 올바르지 않습니다 ({type(e).__name__}).") from e

    def _call_openai(self, prompt: str) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": "gpt-4o",
            "messages": [
                {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=25)
            if resp.status_code == 200:
                data = resp.json()
                return json.loads(data["choices"][0]["message"]["content"])
        except Exception:
            pass
        return None

    def _call_pickle(self, prompt: str) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        url = f"{settings.PICKLE_BASE_URL.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": settings.PICKLE_MODEL,
            "messages": [
                {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2,
            # 추론 토큰이 출력 예산을 잡아먹어 JSON 본문이 잘리는 것을 막는다
            "max_tokens": PICKLE_ANALYSIS_MAX_TOKENS,
        }
        started = time.monotonic()
        try:
            # pickle 은 분석 응답이 25초를 넘기는 경우가 있어 60초로 둔다 (다른 프로바이더는 25초 유지)
            resp = requests.post(url, headers=headers, json=payload, timeout=PICKLE_ANALYSIS_TIMEOUT)
        except requests.Timeout:
            logger.warning("pickle analysis failed: timeout after %.1fs", time.monotonic() - started)
            return None
        except requests.RequestException as e:
            logger.warning("pickle analysis failed: network %s after %.1fs", type(e).__name__, time.monotonic() - started)
            return None

        elapsed = time.monotonic() - started
        if resp.status_code != 200:
            logger.warning("pickle analysis failed: HTTP %s after %.1fs", resp.status_code, elapsed)
            return None

        try:
            text = resp.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            logger.warning("pickle analysis failed: unexpected response shape after %.1fs", elapsed)
            return None

        m = re.search(r'\{.*\}', text, re.DOTALL)
        if not m:
            logger.warning("pickle analysis failed: no JSON object in content (%d chars) after %.1fs", len(text), elapsed)
            return None
        try:
            result = json.loads(m.group(0))
        except ValueError:
            logger.warning("pickle analysis failed: JSON parse error after %.1fs", elapsed)
            return None
        logger.info("pickle analysis ok in %.1fs", elapsed)
        return result

    def _call_anthropic(self, prompt: str) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        payload = {
            "model": "claude-3-5-sonnet-20241022",
            "max_tokens": 3000,
            "system": ANALYSIS_SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=25)
            if resp.status_code == 200:
                text = resp.json()["content"][0]["text"]
                m = re.search(r'\{.*\}', text, re.DOTALL)
                if m:
                    return json.loads(m.group(0))
        except Exception:
            pass
        return None

    def analyze(self, ctx: TrackContext) -> MusicAnalysisResult:
        """AI 한 번 호출로 모든 분석 항목을 채운다. 자료 수집 결과는 참고용이다.
        API 키가 없거나 AI 호출이 실패하면 AnalysisError 를 던진다 (빈 결과를 만들지 않는다)."""
        if not self.api_key:
            raise AnalysisError("AI API 키가 없습니다.")
        prompt = generate_analysis_prompt(ctx)

        if self.provider == "gemini":
            raw_json = self._call_gemini(prompt)
        elif self.provider == "openai":
            raw_json = self._call_openai(prompt)
        elif self.provider == "pickle":
            raw_json = self._call_pickle(prompt)
        elif self.provider == "anthropic":
            raw_json = self._call_anthropic(prompt)
        else:
            raise AnalysisError(f"지원하지 않는 AI 제공자입니다: {self.provider}")

        if not raw_json:
            raise AnalysisError("AI 응답을 받지 못했습니다. 키나 제공자를 확인하고 다시 시도해 주세요.")
        try:
            return self._build_result(raw_json, ctx, self.provider)
        except Exception as e:
            logger.warning("AI 응답 스키마 변환 실패 (provider=%s): %s", self.provider, e)
            raise AnalysisError(f"AI 응답 형식이 올바르지 않습니다 ({type(e).__name__}).") from e

    @staticmethod
    def _fill_from_facts(raw_json: Dict[str, Any], ctx: TrackContext) -> Dict[str, Any]:
        """모델이 비워 둔 항목이라도 수집 팩트에 원문 값이 있으면 그 값을 FACT 로 채운다 (추측 아님, 원문 값)."""
        if not isinstance(raw_json, dict):
            return raw_json
        # 팩트 필드 -> (섹션, 항목) 매핑
        mapping = {
            "Producer": ("production", "producer_engineer"),
            "Studio": ("production", "recording_gear_studio"),
            "Recorded": ("production", "recording_gear_studio"),
        }
        for f in ctx.facts:
            target = mapping.get(f.field)
            if not target or not f.value:
                continue
            section, item = target
            sec = raw_json.get(section)
            if not isinstance(sec, dict):
                sec = {}
                raw_json[section] = sec
            cur = sec.get(item)
            if isinstance(cur, str):
                cur = {"status": "fact", "content": cur}
            if not isinstance(cur, dict):
                cur = {}
            if not str(cur.get("content") or "").strip():
                cur = {"status": "FACT", "content": f.value, "source": f.source_name}
                sec[item] = cur
        return raw_json

    @staticmethod
    def _text(value: Any, fallback: str = "") -> str:
        """모델이 null, 숫자, 리스트, dict로 준 값을 문자열로 바꾼다."""
        return _text(value, fallback)

    @staticmethod
    def _to_bool(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in ("true", "1", "yes")
        return bool(value)

    @classmethod
    def _sanitize_key_sounds(cls, items: Any) -> list:
        """KeySound 필수 필드를 채운다. 항목이 dict가 아니면 버린다."""
        if isinstance(items, dict):
            items = [items]
        if not isinstance(items, list):
            return []
        cleaned = []
        for idx, raw in enumerate(items):
            if not isinstance(raw, dict):
                continue
            name = cls._text(
                raw.get("name") or raw.get("title") or raw.get("sound_name"),
                f"sound_{idx + 1}",
            )
            sound_id = cls._text(
                raw.get("sound_id") or raw.get("id"),
                re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_") or f"sound_{idx + 1}",
            )
            raw_effects = raw.get("effects_applied")
            if raw_effects is None:
                raw_effects = raw.get("effects")
            if isinstance(raw_effects, list):
                effects = [cls._text(e) for e in raw_effects if cls._text(e)]
            elif isinstance(raw_effects, str):
                effects = [part.strip() for part in raw_effects.split(",") if part.strip()]
            else:
                effects = []
            cleaned.append({
                "sound_id": sound_id,
                "name": name,
                "instrument_type": cls._text(
                    raw.get("instrument_type") or raw.get("instrument") or raw.get("category"),
                    "Unknown",
                ),
                "role_in_mix": cls._text(raw.get("role_in_mix") or raw.get("role")),
                "tonal_characteristics": cls._text(
                    raw.get("tonal_characteristics") or raw.get("description") or raw.get("tone") or raw.get("characteristics")
                ),
                "playing_technique": cls._text(raw.get("playing_technique") or raw.get("technique")),
                "effects_applied": effects,
                "is_verified": cls._to_bool(raw.get("is_verified", False)),
                "evidence_level": cls._text(raw.get("evidence_level"), "none"),
                "evidence_source": cls._text(raw.get("evidence_source")) or None,
                "evidence_quote": cls._text(raw.get("evidence_quote")) or None,
            })
        return cleaned

    @classmethod
    def _sanitize_notes(cls, items: Any) -> List[str]:
        """key_sound_notes를 문자열 리스트로 정제한다."""
        if items is None:
            return []
        if isinstance(items, str):
            text = items.strip()
            return [text] if text else []
        if isinstance(items, list):
            return [cls._text(x) for x in items if cls._text(x)]
        text = cls._text(items)
        return [text] if text else []

    def _build_result(self, raw_json: Any, ctx: TrackContext, provider: str) -> MusicAnalysisResult:
        if isinstance(raw_json, list) and raw_json and isinstance(raw_json[0], dict):
            raw_json = raw_json[0]
        if not isinstance(raw_json, dict):
            raw_json = {}
        raw_json = self._fill_from_facts(raw_json, ctx)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        return MusicAnalysisResult(
            track_title=self._text(raw_json.get("track_title"), ctx.official_title or ""),
            artist=self._text(raw_json.get("artist"), ctx.official_artist or ""),
            release_year=self._text(raw_json.get("release_year"), ctx.release_date or ""),
            genre=self._text(raw_json.get("genre"), ", ".join(ctx.genres)),
            # 모델이 섹션이나 항목을 빼먹어도 전체를 버리지 않는다. 빠진 항목은 UNVERIFIED 빈 값으로 채운다.
            harmony=HarmonyAnalysis(**_section(raw_json, "harmony", HarmonyAnalysis)),
            rhythm=RhythmAnalysis(**_section(raw_json, "rhythm", RhythmAnalysis)),
            instruments=InstrumentsAnalysis(**_section(raw_json, "instruments", InstrumentsAnalysis)),
            sound=SoundAnalysis(**_section(raw_json, "sound", SoundAnalysis)),
            production=ProductionAnalysis(**_section(raw_json, "production", ProductionAnalysis)),
            key_sounds=[KeySound(**ks) for ks in self._sanitize_key_sounds(raw_json.get("key_sounds"))],
            key_sound_notes=self._sanitize_notes(raw_json.get("key_sound_notes")),
            raw_facts_collected=[
                {
                    "category": str(f.category or ""),
                    "field": str(f.field or ""),
                    "value": str(f.value or ""),
                    "source": str(f.source_name or ""),
                }
                for f in ctx.facts
            ],
            analyzer_provider=provider,
            analyzed_at=now_str,
            cover_url=ctx.cover_url,
        )
