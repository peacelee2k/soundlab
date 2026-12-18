"""사용자 장비 등록 API (계획 문서 5장, 4단계 2차).

- 등록/조회/삭제 모두 로그인 필요. 소유자 장비만 보이고 수정된다.
- AI 조사는 이 API 에 없다 (외부 유료 호출 승인 전). 사용자가 직접 입력한 모듈/파라미터를 저장한다.
- 파라미터 근거 규칙:
    verified  : 공식 매뉴얼 URL 필수
    estimated : 근거 문장(evidence_note) 필수
  근거가 없는 파라미터는 거부한다 (계획 5.3 4번: 확인 불가는 목록에 넣지 않음).
- 공용 시드 장비와 같은 gear_key 는 만들 수 없다 (시드 덮어쓰기 방지).
"""
import json
import re
from datetime import datetime
from typing import List, Optional

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.library import require_library_user
from app.api.search import MIN_KEY_LEN, MAX_KEY_LEN

# 장비 조사에 쓸 유일한 AI 제공자 (피클 게이트웨이). 다른 제공자 경로는 열지 않는다.
RESEARCH_PROVIDER = "pickle"
from app.config import settings
from app.v2 import store as v2_store
from app.core.gear_research import research_gear
from app.core.gear_whitelist import GEARS
from app.core.recipe_generator import GenerationError
from app.db.database import get_connection, insert_id

router = APIRouter(prefix="/api/gears", tags=["gears"])

KEY_RE = re.compile(r"^[a-z][a-z0-9_]{2,39}$")
EVIDENCE_LEVELS = ("verified", "estimated")


class ParamIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    unit: str = Field(default="", max_length=40)
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    enum: Optional[List[str]] = None
    evidence: str = Field(description="verified | estimated")
    evidence_url: Optional[str] = Field(default=None, max_length=500)
    evidence_note: Optional[str] = Field(default=None, max_length=500)


class ModuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    type_label: str = Field(default="", max_length=80)
    params: List[ParamIn] = Field(default_factory=list)


class GearIn(BaseModel):
    gear_key: str
    label: str = Field(min_length=1, max_length=120)
    vendor: str = Field(default="", max_length=80)
    model: str = Field(default="", max_length=80)
    version: str = Field(default="", max_length=40)
    kind: str = Field(default="plugin", max_length=20)
    modules: List[ModuleIn] = Field(min_length=1)


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _validate(req: GearIn) -> None:
    if req.gear_key in GEARS:
        raise HTTPException(status_code=400, detail="공용 장비와 같은 키는 사용할 수 없습니다.")
    if not KEY_RE.match(req.gear_key):
        raise HTTPException(status_code=400, detail="장비 키는 영문 소문자, 숫자, 밑줄로 3~40자여야 합니다.")
    seen_mod = set()
    for m in req.modules:
        if m.name in seen_mod:
            raise HTTPException(status_code=400, detail=f"모듈 이름이 중복됩니다: {m.name}")
        seen_mod.add(m.name)
        seen_param = set()
        for p in m.params:
            if p.name in seen_param:
                raise HTTPException(status_code=400, detail=f"파라미터 이름이 중복됩니다: {m.name}/{p.name}")
            seen_param.add(p.name)
            if p.evidence not in EVIDENCE_LEVELS:
                raise HTTPException(status_code=400, detail=f"근거 등급은 verified 또는 estimated 입니다: {p.name}")
            if p.evidence == "verified" and not (p.evidence_url or "").strip():
                raise HTTPException(status_code=400, detail=f"verified 파라미터는 출처 URL이 필요합니다: {p.name}")
            if p.evidence == "estimated" and not (p.evidence_note or "").strip():
                raise HTTPException(status_code=400, detail=f"estimated 파라미터는 근거 문장이 필요합니다: {p.name}")
            if p.min_value is not None and p.max_value is not None and p.min_value > p.max_value:
                raise HTTPException(status_code=400, detail=f"최소값이 최대값보다 큽니다: {p.name}")
            if p.enum is not None and len(p.enum) == 0:
                raise HTTPException(status_code=400, detail=f"열거값 목록이 비어 있습니다: {p.name}")


def _source_label(req: GearIn) -> str:
    # 모든 파라미터가 verified 면 사용자 장비도 verified 로 표시. 하나라도 estimated 면 estimated.
    levels = {p.evidence for m in req.modules for p in m.params}
    if levels and levels == {"verified"}:
        return "user_verified"
    return "user_estimated" if levels else "user_unverified"


@router.post("")
def create_gear(req: GearIn, user: dict = Depends(require_library_user)):
    _validate(req)
    now = _now()
    with get_connection() as conn:
        dup = conn.execute(
            "SELECT id FROM gear_profiles WHERE owner_user_id=? AND gear_key=?", (user["id"], req.gear_key)
        ).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail="같은 키의 장비가 이미 있습니다.")

        profile_id = insert_id(
            conn,
            "INSERT INTO gear_profiles (owner_user_id, gear_key, label, vendor, model, version, kind, source, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user["id"], req.gear_key, req.label, req.vendor, req.model, req.version, req.kind,
             _source_label(req), now, now),
        )
        for pos, m in enumerate(req.modules):
            module_id = insert_id(
                conn,
                "INSERT INTO gear_modules (profile_id, name, type_label, position) VALUES (?, ?, ?, ?)",
                (profile_id, m.name, m.type_label, pos),
            )
            for p in m.params:
                conn.execute(
                    "INSERT INTO gear_params (module_id, name, unit, min_value, max_value, enum_json, evidence, evidence_url, evidence_note) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (module_id, p.name, p.unit, p.min_value, p.max_value,
                     json.dumps(p.enum, ensure_ascii=False) if p.enum else None,
                     p.evidence, p.evidence_url, p.evidence_note),
                )
    return {"status": "success", "gear_key": req.gear_key, "source": _source_label(req)}


class ResearchRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    # 사용자 키는 이 요청에만 쓰고 저장하지 않는다 (검색 API 와 같은 정책).
    # 키를 주지 않으면 서버 키(피클)를 쓴다. 서버 키는 피클만 대상이다.
    provider: Optional[str] = None
    api_key: Optional[str] = None


RESEARCH_PROVIDERS = ("gemini", "openai", "anthropic", "pickle")


@router.post("/research")
def research(req: ResearchRequest, user: dict = Depends(require_library_user)):
    """AI 장비 조사. 초안만 돌려주며 저장하지 않는다. 사용자는 초안을 확인한 뒤 POST /api/gears 로 저장한다."""
    provider = (req.provider or "").strip().lower() or RESEARCH_PROVIDER
    if provider not in RESEARCH_PROVIDERS:
        raise HTTPException(status_code=400, detail="지원하지 않는 AI 제공자입니다.")

    user_key = (req.api_key or "").strip()
    if user_key:
        if not (MIN_KEY_LEN <= len(user_key) <= MAX_KEY_LEN) or any(c.isspace() for c in user_key):
            raise HTTPException(status_code=400, detail="API 키 형식이 올바르지 않습니다.")
        key = user_key
    else:
        # 서버 키는 피클만 있다. 다른 제공자는 사용자가 자기 키를 직접 넣어야 한다 (유료 호출 주체 명확화).
        if provider != RESEARCH_PROVIDER:
            raise HTTPException(status_code=400, detail=f"{provider} 를 쓰려면 내 API 키를 입력해 주세요.")
        try:
            from app.readonly import require_user_key_in_readonly
            require_user_key_in_readonly(has_user_key=False)
        except PermissionError as e:
            raise HTTPException(status_code=403, detail=str(e))
        key = settings.PICKLE_API_KEY
        if not key:
            raise HTTPException(status_code=503, detail="서버 AI 키가 설정되지 않았습니다. 내 API 키를 입력해 주세요.")
        try:
            v2_store.consume_server_ai(int(user["id"]), "gear_research")
        except v2_store.DailyLimitExceeded:
            raise HTTPException(status_code=429, detail=v2_store.daily_limit_message())

    try:
        result = research_gear(req.name, provider, key)
    except GenerationError as e:
        code = 504 if e.code == "timeout" else 502
        raise HTTPException(status_code=code, detail=f"장비 조사에 실패했습니다: {e}")
    return {"status": "success", **result}


@router.get("")
def list_my_gears(user: dict = Depends(require_library_user)):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT gear_key, label, vendor, model, version, kind, source FROM gear_profiles WHERE owner_user_id=? ORDER BY id",
            (user["id"],),
        ).fetchall()
    return {"status": "success", "gears": [dict(r) for r in rows]}


@router.delete("/{gear_key}")
def delete_my_gear(gear_key: str, user: dict = Depends(require_library_user)):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM gear_profiles WHERE owner_user_id=? AND gear_key=?", (user["id"], gear_key)
        ).fetchone()
        if row is None:
            # 다른 사용자/공용 장비도 여기서는 존재하지 않는 것으로 처리한다
            raise HTTPException(status_code=404, detail="장비를 찾을 수 없습니다.")
        conn.execute("DELETE FROM gear_profiles WHERE id=?", (row["id"],))
    return {"status": "success"}
