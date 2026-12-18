"""음악 분석 스키마 v2 (6개 영역, 동적 섹션) 와 v1 호환 변환.

- v1: 고정 5대 차원 필드 (harmony, rhythm, instruments, sound, production). schema_version 없음.
- v2: sections 목록. 영역 명칭은 "음악 분석" 이며 "5대" 를 쓰지 않는다.

기존 저장 JSON 은 덮어쓰지 않는다. 읽을 때 to_v2() 로 변환해서 보여준다.
"""
from typing import Any, Dict, List, Optional

SCHEMA_VERSION = 2

# 기본 6개 영역 (계획 문서 4.2). 곡 특성에 따라 섹션을 추가할 수 있다.
DEFAULT_SECTIONS = [
    ("melody", "선율"),
    ("harmony", "화성"),
    ("rhythm", "리듬"),
    ("structure", "곡의 구성"),
    ("instrumentation", "악기 및 편곡"),
    ("sound", "사운드"),
]

VALID_STATUS = ("FACT", "INFERRED", "UNVERIFIED")


def _item(label: str, raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    raw = raw or {}
    status = str(raw.get("status") or "UNVERIFIED").upper()
    if status not in VALID_STATUS:
        status = "UNVERIFIED"
    sources = []
    if raw.get("source"):
        # v1 은 출처를 문자열로만 가졌다. v2 형태로 옮긴다 (URL 은 알 수 없으므로 title 에만 둔다)
        sources.append({"title": str(raw["source"]), "url": None, "retrieved_at": None})
    return {
        "label": label,
        "content": str(raw.get("content") or ""),
        "details": str(raw.get("details") or ""),
        "status": status,
        "confidence": str(raw.get("confidence") or ""),
        "sources": sources,
    }


# v1 필드 -> v2 섹션 매핑. (v1 키, v2 섹션 key, 항목 라벨 목록: (v1 필드, 라벨))
_V1_MAP = [
    ("harmony", "harmony", [("key", "조성"), ("progression", "코드 진행"), ("characteristics", "화성적 특징")]),
    ("rhythm", "rhythm", [("bpm", "템포"), ("time_signature", "박자"), ("groove_style", "그루브")]),
    ("instruments", "instrumentation", [("primary_instruments", "주요 악기"), ("layering", "레이어링"), ("vocal_style", "보컬")]),
    ("sound", "sound", [("tonal_balance", "톤 밸런스"), ("saturation_distortion", "디스토션/질감"), ("spatial_reverb_delay", "공간감")]),
    ("production", "sound", [("mix_balance", "믹스 밸런스"), ("producer_engineer", "프로듀서/엔지니어"), ("recording_gear_studio", "녹음 스튜디오/장비")]),
]


def is_v2(data: Dict[str, Any]) -> bool:
    return isinstance(data, dict) and data.get("schema_version") == SCHEMA_VERSION


def to_v2(data: Dict[str, Any]) -> Dict[str, Any]:
    """v1 또는 v2 분석 dict 를 v2 형태로 돌려준다. 입력은 변경하지 않는다."""
    if is_v2(data):
        return data

    base = {k: data.get(k) for k in ("track_title", "artist", "release_year", "genre") if k in data}
    sections_map = {key: {"key": key, "title": title, "items": []} for key, title in DEFAULT_SECTIONS}

    for v1_key, sec_key, labels in _V1_MAP:
        block = data.get(v1_key) or {}
        for field, label in labels:
            if field in block:
                sections_map[sec_key]["items"].append(_item(label, block.get(field)))

    sections = [s for s in sections_map.values() if s["items"]]

    return {
        **base,
        "schema_version": SCHEMA_VERSION,
        "sections": sections,
        "key_sounds": data.get("key_sounds") or [],
        "raw_facts_collected": data.get("raw_facts_collected") or [],
        "analyzer_provider": data.get("analyzer_provider", "unknown"),
        "analyzed_at": data.get("analyzed_at", ""),
        "cover_url": data.get("cover_url"),
        "converted_from": 1,
    }


def section_titles(data: Dict[str, Any]) -> List[str]:
    return [s["title"] for s in to_v2(data)["sections"]]
