import json
import logging
from app.core.key_sounds import extract_key_sounds
import os
import re
import time
from datetime import datetime
from typing import Dict, Any, Optional, List
import requests

logger = logging.getLogger(__name__)

PICKLE_ANALYSIS_TIMEOUT = 60
PICKLE_ANALYSIS_MAX_TOKENS = 8000

_STATUS_MAP = {"fact": "FACT", "inferred": "INFERRED", "estimated": "INFERRED", "unverified": "UNVERIFIED"}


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
        if not isinstance(item, dict):
            item = {}
        item = dict(item)
        status = _STATUS_MAP.get(str(item.get("status", "")).strip().lower(), "UNVERIFIED")
        content = item.get("content") or ""
        if not str(content).strip():
            status, content = "UNVERIFIED", ""
        item["status"] = status
        item["content"] = str(content)
        out[field] = item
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
주어진 음악의 수집된 메타데이터와 공식 팩트 자료를 기반으로 음악 분석 영역(화성, 리듬, 악기 구성, 사운드 질감, 프로덕션) 및 대표 사운드를 분석하십시오.

[분석 원칙 - 엄격 준수]
1. 증거 구분:
   - FACT: 공식 크레딧, 발매 정보, 녹음 스튜디오 등 제공된 자료에서 직접 확인된 사실.
   - INFERRED: 음악 이론, 시대적 장르 관행, 프로듀서 성향에 근거한 타당한 AI 추정/해석.
   - UNVERIFIED: 실제 멀티트랙 스템 확인 없이는 단정할 수 없거나 자료가 없는 항목 (날조 금지).
2. 출처 명시: 확인된 사실(FACT)에는 반드시 출처를 표기하십시오.
3. 대표 사운드: 곡의 정체성을 대표하는 사운드 1~2개(예: 퍼즈 기타, 신스 리프, 신스 베이스 등)를 상세히 분리 식별하십시오.
4. 출력 형식: 반드시 유효한 JSON 형식으로만 응답해야 합니다. 마크다운 백틱 없이 순수 JSON만 반환하십시오.
"""

def generate_analysis_prompt(ctx: TrackContext) -> str:
    facts_str = "\n".join([f"- [{f.category}] {f.field}: {f.value} (출처: {f.source_name})" for f in ctx.facts])
    snippets_str = "\n\n".join(ctx.article_snippets[:3])

    return f"""다음 곡을 분석하여 지정된 JSON 구조로 작성해 주십시오.

[곡 기본 정보]
- 곡명: {ctx.official_title}
- 아티스트: {ctx.official_artist}
- 발매일: {ctx.release_date or '미상'}
- 장르: {', '.join(ctx.genres) if ctx.genres else '미상'}

[확인된 팩트 데이터]
{facts_str if facts_str else '(확인된 공식 데이터 없음)'}

[관련 기사 및 녹음 발췌본]
{snippets_str if snippets_str else '(상세 발췌문 없음)'}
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
            resp = requests.post(url, json=payload, timeout=25)
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
        except Exception:
            pass
        return None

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

    def _generate_rule_based_fallback(self, ctx: TrackContext) -> Dict[str, Any]:
        """API 키가 없거나 외부 통신이 불가할 때 동작하는 팩트 기반 폴백.

        원칙 6: 수집된 팩트(스튜디오, 프로듀서, 녹음 시기)와 자료의 악기 언급만 채운다.
        장르 이름으로 키, BPM, 코드 진행, 장비 등 음악 값을 추정해 넣지 않는다.
        근거가 없는 항목은 content 를 비우고 status 를 UNVERIFIED 로 둔다.
        """
        key_sounds_found, key_sound_notes = extract_key_sounds(ctx)
        studio_fact = next((f.value for f in ctx.facts if f.field == "Studio"), None)
        producer_fact = next((f.value for f in ctx.facts if f.field == "Producer"), None)
        recorded_fact = next((f.value for f in ctx.facts if f.field == "Recorded"), None)
        genre_str = ", ".join(ctx.genres) if ctx.genres else ""

        def _unverified(detail: str = "수집 자료에서 확인되지 않음") -> Dict[str, Any]:
            return {"status": "UNVERIFIED", "content": "", "source": None, "confidence": "0%", "details": detail}

        return {
            "track_title": ctx.official_title,
            "artist": ctx.official_artist,
            "release_year": ctx.release_date or "",
            "genre": genre_str,
            "harmony": {
                "key": _unverified(),
                "progression": _unverified(),
                "characteristics": _unverified(),
            },
            "rhythm": {
                "bpm": _unverified(),
                "time_signature": _unverified(),
                "groove_style": _unverified(),
            },
            "instruments": {
                "primary_instruments": _unverified(),
                "layering": _unverified(),
                "vocal_style": _unverified(),
            },
            "sound": {
                "tonal_balance": _unverified(),
                "saturation_distortion": _unverified(),
                "spatial_reverb_delay": _unverified(),
            },
            "production": {
                "mix_balance": _unverified(),
                "producer_engineer": {
                    "status": "FACT" if producer_fact else "UNVERIFIED",
                    "content": producer_fact or "공식 크레딧 프로듀서 확인 불가",
                    "source": "Wikipedia / Liner Notes" if producer_fact else None,
                    "confidence": "100%" if producer_fact else "40%",
                    "details": f"공식 앨범 제작 프로듀서: {producer_fact}" if producer_fact else "공식 데이터베이스 미확인"
                },
                "recording_gear_studio": {
                    "status": "FACT" if studio_fact else "UNVERIFIED",
                    "content": f"{studio_fact} (녹음 시기: {recorded_fact})" if studio_fact else "공식 확인된 스튜디오 없음",
                    "source": "Wikipedia" if studio_fact else None,
                    "confidence": "100%" if studio_fact else "40%",
                    "details": f"녹음 장소 및 일정 공식 확인: {studio_fact}" if studio_fact else "스튜디오 미확인"
                }
            },
            # 대표 사운드는 수집 자료의 악기 언급에서만 만든다 (계획 6.2)
            "key_sounds": key_sounds_found,
            "key_sound_notes": key_sound_notes,
        }

    def analyze(self, ctx: TrackContext) -> MusicAnalysisResult:
        prompt = generate_analysis_prompt(ctx)
        raw_json = None

        if self.api_key:
            if self.provider == "gemini":
                raw_json = self._call_gemini(prompt)
            elif self.provider == "openai":
                raw_json = self._call_openai(prompt)
            elif self.provider == "pickle":
                raw_json = self._call_pickle(prompt)
            elif self.provider == "anthropic":
                raw_json = self._call_anthropic(prompt)

        if raw_json:
            try:
                return self._build_result(raw_json, ctx, self.provider)
            except Exception as e:
                # LLM 응답이 스키마와 맞지 않으면 500 대신 규칙 기반 결과로 대체한다
                logger.warning(
                    "LLM 응답 스키마 불일치, 규칙 기반 결과로 대체합니다 (provider=%s): %s",
                    self.provider, type(e).__name__,
                )

        return self._build_result(self._generate_rule_based_fallback(ctx), ctx, "fact_heuristic_engine")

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

    def _build_result(self, raw_json: Dict[str, Any], ctx: TrackContext, provider: str) -> MusicAnalysisResult:
        raw_json = self._fill_from_facts(raw_json, ctx)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        return MusicAnalysisResult(
            track_title=raw_json.get("track_title", ctx.official_title),
            artist=raw_json.get("artist", ctx.official_artist),
            release_year=str(raw_json.get("release_year") or ctx.release_date or ""),
            genre=raw_json.get("genre") or ", ".join(ctx.genres),
            # 모델이 섹션이나 항목을 빼먹어도 전체를 버리지 않는다. 빠진 항목은 UNVERIFIED 빈 값으로 채운다.
            harmony=HarmonyAnalysis(**_section(raw_json, "harmony", HarmonyAnalysis)),
            rhythm=RhythmAnalysis(**_section(raw_json, "rhythm", RhythmAnalysis)),
            instruments=InstrumentsAnalysis(**_section(raw_json, "instruments", InstrumentsAnalysis)),
            sound=SoundAnalysis(**_section(raw_json, "sound", SoundAnalysis)),
            production=ProductionAnalysis(**_section(raw_json, "production", ProductionAnalysis)),
            key_sounds=[KeySound(**ks) for ks in raw_json.get("key_sounds", [])],
            key_sound_notes=list(raw_json.get("key_sound_notes", []) or []),
            raw_facts_collected=[
                {"category": f.category, "field": f.field, "value": f.value, "source": f.source_name}
                for f in ctx.facts
            ],
            analyzer_provider=provider,
            analyzed_at=now_str
        )
