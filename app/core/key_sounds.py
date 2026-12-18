"""곡별 대표 사운드 추출 (계획 문서 6.2, 5단계 1차).

원칙
- 근거가 없는 사운드는 만들지 않는다.
- 장르 템플릿(장르 키워드로 고정 문장을 넣는 방식)은 근거가 아니므로 사용하지 않는다.
- 근거는 수집된 자료(팩트, 기사 스니펫)에 나온 악기 언급뿐이다.
- 자료가 부족하면 빈 목록과 안내 문구를 돌려준다.

각 항목은 evidence_level(source_text | none)과 evidence_source(자료 출처)를 가진다.
"""
import re
from typing import Dict, List, Tuple

# 악기 키워드 -> (표준 악기 분류, 사운드 식별자, 표시 이름)
_INSTRUMENT_KEYWORDS: List[Tuple[re.Pattern, str, str, str]] = [
    (re.compile(r"\bdistortion|\bdistorted\b|\bfuzz\b|\boverdrive\b", re.I), "Electric Guitar", "distorted_guitar", "디스토션 기타"),
    (re.compile(r"\bacoustic guitar\b", re.I), "Acoustic Guitar", "acoustic_guitar", "어쿠스틱 기타"),
    (re.compile(r"\belectric guitar\b|\bguitar\b", re.I), "Electric Guitar", "electric_guitar", "일렉트릭 기타"),
    (re.compile(r"\bbass\b|\bbass guitar\b", re.I), "Bass", "bass_line", "베이스 라인"),
    (re.compile(r"\bsynth(esizer|s)?\b|\bsynthesizer\b", re.I), "Synthesizer", "synth_lead", "신디사이저"),
    (re.compile(r"\bdrum(s| kit)?\b", re.I), "Drums", "drum_kit", "드럼"),
    (re.compile(r"\bpiano\b|\bkeyboard\b|\bkeys\b", re.I), "Keyboard", "keys", "건반"),
    (re.compile(r"\bstrings?\b|\borchestra\b", re.I), "Strings", "strings", "현악"),
    (re.compile(r"\bhorns?\b|\bbrass\b|\btrumpet\b|\bsaxophone\b", re.I), "Brass", "brass", "관악"),
]


def _texts(ctx) -> List[Tuple[str, str]]:
    """(문장, 출처) 목록. 출처는 팩트의 source_name 이나 자료 출처 목록에서 가져온다."""
    out: List[Tuple[str, str]] = []
    for f in getattr(ctx, "facts", []) or []:
        val = str(getattr(f, "value", "") or "")
        if val:
            out.append((val, str(getattr(f, "source_name", "") or "수집 자료")))
    default_src = (getattr(ctx, "sources", None) or ["수집 자료"])[0]
    for snip in getattr(ctx, "article_snippets", []) or []:
        if snip:
            out.append((str(snip), str(default_src)))
    return out


def extract_key_sounds(ctx) -> Tuple[List[Dict], List[str]]:
    """자료에서 악기 언급을 찾아 대표 사운드 목록을 만든다.

    반환: (key_sounds, uncertainty 안내 문구 목록)
    """
    found: Dict[str, Dict] = {}
    for text, source in _texts(ctx):
        for pattern, instrument, sid, label in _INSTRUMENT_KEYWORDS:
            if sid in found:
                continue
            m = pattern.search(text)
            if not m:
                continue
            found[sid] = {
                "sound_id": sid,
                "name": label,
                "instrument_type": instrument,
                "role_in_mix": "자료에 언급된 악기",
                "tonal_characteristics": "자료에 음색 설명 없음 (추정 불가)",
                "playing_technique": "자료에 연주 기법 설명 없음",
                "effects_applied": [],
                "is_verified": False,
                "evidence_level": "source_text",
                "evidence_source": source,
                "evidence_quote": text[max(0, m.start() - 40): m.end() + 40].strip(),
            }

    if not found:
        return [], [
            "자료 부족: 수집된 자료에서 대표 사운드(악기 언급)를 찾지 못했습니다. "
            "목표 사운드를 직접 설명해 레시피를 생성할 수 있습니다."
        ]
    return list(found.values()), []
