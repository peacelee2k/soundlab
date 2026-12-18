"""v2 API: 가입(인증 없음)/로그인/로그아웃, 사이트 설정 편집(관리자 전용)."""
import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import BaseModel, Field

from app.core.gear_mapper import GearMapper
from app.v2 import store
from app.v2.ranges import is_numeric_unit, range_for
from app.db.database import insert_id
from app.v2.store import get_connection

_mapper = GearMapper()

router = APIRouter(prefix="/api/v2", tags=["v2"])

COOKIE = "sc_v2_session"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignupIn(BaseModel):
    email: str = Field(..., max_length=200)
    password: str = Field(..., min_length=store.PASSWORD_MIN_LEN, max_length=200)
    display_name: str = Field(..., min_length=1, max_length=40)


class LoginIn(BaseModel):
    email: str
    password: str


class ConfigIn(BaseModel):
    config: Dict[str, Any]


def _require_user(token: Optional[str]) -> Dict[str, Any]:
    user = store.user_from_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    return user


def _require_admin(token: Optional[str]) -> Dict[str, Any]:
    user = _require_user(token)
    if not user["is_admin"]:
        raise HTTPException(status_code=403, detail="관리자만 사용할 수 있습니다.")
    return user


# 공개 HTTPS 배포에서는 SOUNDCRAFT_COOKIE_SECURE=1 로 켠다.
# 로컬 HTTP(127.0.0.1)에서 켜면 브라우저가 쿠키를 저장하지 않으므로 기본값은 끈 상태.
COOKIE_SECURE = os.getenv("SOUNDCRAFT_COOKIE_SECURE", "0").strip() in ("1", "true", "yes")


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE, token, max_age=store.SESSION_DAYS * 86400, httponly=True,
        samesite="lax", path="/", secure=COOKIE_SECURE,
    )


@router.put("/analysis")
def save_analysis(payload: Dict[str, Any], sc_v2_session: Optional[str] = Cookie(default=None)):
    """로그인한 사용자의 최근 분석 결과를 서버에 저장한다. 사용자당 1건만 유지한다."""
    user = _require_user(sc_v2_session)
    if not isinstance(payload.get("analysis"), dict):
        raise HTTPException(status_code=400, detail="analysis 객체가 필요합니다.")
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute("DELETE FROM v2_analyses WHERE user_id = ?", (user["id"],))
        conn.execute(
            "INSERT INTO v2_analyses (user_id, analysis_json, created_at) VALUES (?, ?, ?)",
            (user["id"], json.dumps(payload["analysis"], ensure_ascii=False), now),
        )
    return {"status": "success", "saved_at": now}


@router.get("/analysis")
def get_analysis(sc_v2_session: Optional[str] = Cookie(default=None)):
    user = _require_user(sc_v2_session)
    with get_connection() as conn:
        row = conn.execute(
            "SELECT analysis_json, created_at FROM v2_analyses WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (user["id"],),
        ).fetchone()
    if row is None:
        return {"status": "success", "analysis": None}
    return {"status": "success", "analysis": json.loads(row["analysis_json"]), "saved_at": row["created_at"]}


@router.get("/sounds")
def sound_list():
    """대표 사운드 목록과 장비별 레시피 지정 상태 (unset 이면 값 미지정)."""
    from app.core.sound_recipes import list_sounds
    return {"status": "success", "sounds": list_sounds()}


@router.get("/sound-recipe")
def sound_recipe(sound_id: str, gear: str = "guitar_rig"):
    """사운드 + 장비의 레시피.
    - fuzz_chorus_guitar: 기존 GearMapper 레시피 (기존 값 그대로)
    - 템플릿에 값이 있으면 그 체인
    - 값이 없으면 status = unset (체인 비어 있음)
    """
    from dataclasses import asdict as _asdict
    from app.core.sound_recipes import get_template
    if gear not in ("guitar_rig", "ableton", "kurzweil"):
        raise HTTPException(status_code=400, detail=f"지원하지 않는 장비입니다: {gear}")
    if sound_id == "fuzz_chorus_guitar":
        recipe = _asdict(_mapper.generate_fuzz_recipe(gear))
        return {"status": "ready", "sound_id": sound_id, "recipe": recipe}
    tmpl = get_template(sound_id, gear)
    if tmpl["status"] == "unknown":
        raise HTTPException(status_code=404, detail=f"알 수 없는 사운드입니다: {sound_id}")
    if tmpl["status"] == "unset" or not tmpl["chain"]:
        return {"status": "unset", "sound_id": sound_id, "sound_name": tmpl["sound_name"], "recipe": None}
    recipe = {
        "sound_id": sound_id,
        "sound_name": tmpl["sound_name"],
        "target_gear": gear,
        "signal_chain": tmpl["chain"],
    }
    return {"status": "ready", "sound_id": sound_id, "recipe": recipe}


class RecipeGenerateIn(BaseModel):
    gear: str = Field(..., max_length=20)
    description: str = Field(..., min_length=1, max_length=1000)
    # 사용자 키는 이 요청에만 쓰고 저장하지 않는다. 없으면 서버 키(로그인 필요).
    provider: Optional[str] = Field(default=None, max_length=20)
    api_key: Optional[str] = Field(default=None, max_length=300)


RECIPE_PROVIDERS = ("gemini", "openai", "anthropic", "pickle")


@router.post("/recipe/generate")
def generate_recipe(body: RecipeGenerateIn, sc_v2_session: Optional[str] = Cookie(default=None)):
    """AI 추천 시작값 레시피 생성.
    - 사용자 키(api_key + provider): 비로그인도 허용. 키는 저장하지 않는다.
    - 서버 키: 로그인 필요 (유료 호출 보호). 서버 키는 기본 제공자(AI_PROVIDER)만 쓴다.
    공식 자료(facts)는 클라이언트 입력을 받지 않는다 (프롬프트 주입 방지). 결과는 항상 ai_suggestion."""
    from app.core.recipe_generator import RecipeGenerator
    from app.config import settings

    user_key = (body.api_key or "").strip()
    provider = (body.provider or "").strip().lower() or None
    if user_key:
        if provider is None:
            raise HTTPException(status_code=400, detail="API 키를 쓰려면 AI 제공자를 함께 선택해 주세요.")
        if provider not in RECIPE_PROVIDERS:
            raise HTTPException(status_code=400, detail="지원하지 않는 AI 제공자입니다.")
        if not (8 <= len(user_key) <= 300) or any(c.isspace() for c in user_key):
            raise HTTPException(status_code=400, detail="API 키 형식이 올바르지 않습니다.")
        result = RecipeGenerator(provider=provider, api_key=user_key).generate(body.gear, body.description, facts=None)
        return result.to_dict()

    # 읽기 전용 모드: 서버 키 경로 차단 (사용자 키 경로는 위에서 이미 반환됨)
    try:
        from app.readonly import require_user_key_in_readonly
        require_user_key_in_readonly(has_user_key=False)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    user = _require_user(sc_v2_session)
    # 서버 키는 기본 제공자(AI_PROVIDER)만 쓴다. 다른 제공자를 고르면 자기 키를 입력하도록 안내한다.
    if provider is not None and provider != settings.DEFAULT_PROVIDER.lower():
        raise HTTPException(status_code=400, detail=f"{provider} 를 쓰려면 내 API 키를 입력해 주세요.")
    try:
        store.consume_server_ai(int(user["id"]), "recipe")
    except store.DailyLimitExceeded:
        raise HTTPException(status_code=429, detail=store.daily_limit_message())
    result = RecipeGenerator().generate(body.gear, body.description, facts=None)
    return result.to_dict()


@router.get("/recipe-ranges")
def recipe_ranges(gear: str = "guitar_rig"):
    """장비별 파라미터 노브 범위. 기존 /api/recipe/fuzz 응답은 바꾸지 않고, 범위만 따로 준다."""
    from dataclasses import asdict
    from fastapi import HTTPException as _HTTPException
    if gear not in ("guitar_rig", "ableton", "kurzweil"):
        raise _HTTPException(status_code=400, detail=f"지원하지 않는 장비입니다: {gear}")
    recipe = asdict(_mapper.generate_fuzz_recipe(gear))
    out = []
    for block in recipe["signal_chain"]:
        for p in block["parameters"]:
            try:
                base = float(str(p["value"]).replace("+", ""))
                numeric = is_numeric_unit(p["unit"])
            except ValueError:
                base, numeric = 0.0, False
            item = {
                "module_order": block["order"],
                "module_name": block["module_name"],
                "param_name": p["name"],
                "unit": p["unit"],
                "value": p["value"],
                "numeric": numeric,
            }
            if numeric:
                item["range"] = range_for(gear, p["unit"], base, block["module_name"], p["name"])
            out.append(item)
    return {"gear": gear, "params": out}


@router.post("/auth/signup")
def signup(body: SignupIn, response: Response):
    email = body.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="이메일 형식이 올바르지 않습니다.")
    if email.split("@", 1)[0] and body.password.lower() == email.split("@", 1)[0].lower():
        raise HTTPException(status_code=400, detail="비밀번호를 이메일 아이디와 다르게 설정해 주세요.")
    with get_connection() as conn:
        exists = conn.execute("SELECT id FROM v2_users WHERE email = ?", (email,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="이미 가입된 이메일입니다.")
        # 최초 가입자만 관리자로 지정하지 않는다. 관리자는 CLI로 지정한다.
        user_id = insert_id(
            conn,
            "INSERT INTO v2_users (email, display_name, password_hash, is_admin, created_at) VALUES (?, ?, ?, 0, ?)",
            (email, body.display_name.strip(), store.hash_password(body.password), store.now_iso()),
        )
        token = store.create_session(conn, user_id)
    _set_cookie(response, token)
    return {"id": user_id, "email": email, "display_name": body.display_name.strip(), "is_admin": False}


@router.post("/auth/login")
def login(body: LoginIn, response: Response):
    email = body.email.strip().lower()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, email, display_name, password_hash, is_admin FROM v2_users WHERE email = ?",
            (email,),
        ).fetchone()
        if row is None or not store.verify_password(body.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 맞지 않습니다.")
        token = store.create_session(conn, row["id"])
    _set_cookie(response, token)
    return {
        "id": row["id"],
        "email": row["email"],
        "display_name": row["display_name"],
        "is_admin": bool(row["is_admin"]),
    }


@router.post("/auth/logout")
def logout(response: Response, sc_v2_session: Optional[str] = Cookie(default=None)):
    store.delete_session(sc_v2_session)
    response.delete_cookie(COOKIE, path="/", secure=COOKIE_SECURE, samesite="lax", httponly=True)
    return {"ok": True}


@router.get("/auth/me")
def me(sc_v2_session: Optional[str] = Cookie(default=None)):
    user = store.user_from_token(sc_v2_session)
    return {"user": user}


# ---------- 사이트 설정 ----------

@router.get("/site")
def get_site(preview: bool = False, sc_v2_session: Optional[str] = Cookie(default=None)):
    """공개 설정은 누구나 조회. preview=1은 관리자만 draft를 받는다."""
    if preview:
        _require_admin(sc_v2_session)
        return {"config": store.get_site("draft"), "which": "draft"}
    return {"config": store.get_site("published"), "which": "published"}


@router.put("/site/draft")
def put_draft(body: ConfigIn, sc_v2_session: Optional[str] = Cookie(default=None)):
    """실시간 편집: 임시 저장만 한다. 실제 화면에는 게시 전까지 반영되지 않는다."""
    _require_admin(sc_v2_session)
    return {"config": store.save_draft(body.config), "which": "draft"}


@router.post("/site/publish")
def publish(sc_v2_session: Optional[str] = Cookie(default=None)):
    _require_admin(sc_v2_session)
    return {"config": store.publish(), "which": "published"}


@router.post("/site/discard")
def discard(sc_v2_session: Optional[str] = Cookie(default=None)):
    _require_admin(sc_v2_session)
    return {"config": store.discard_draft(), "which": "draft"}


@router.get("/site/history")
def history(sc_v2_session: Optional[str] = Cookie(default=None)):
    _require_admin(sc_v2_session)
    return {"items": store.list_history()}


@router.post("/site/history/{history_id}/restore")
def restore(history_id: int, sc_v2_session: Optional[str] = Cookie(default=None)):
    _require_admin(sc_v2_session)
    config = store.restore_history(history_id)
    if config is None:
        raise HTTPException(status_code=404, detail="이력을 찾을 수 없습니다.")
    return {"config": config, "which": "draft"}
