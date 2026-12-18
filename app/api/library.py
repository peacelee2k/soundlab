from dataclasses import asdict
from typing import List, Optional

from typing import Optional as _Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core.gear_mapper import GearMapper
from app.core.excel_exporter import build_library_workbook
from app.db import repository
from app.db.repository import NotFoundError
from app.v2 import store as v2_store


def require_library_user(sc_v2_session: _Optional[str] = Cookie(default=None)) -> dict:
    """라이브러리 API 는 v2 로그인 세션이 있어야 접근할 수 있다 (비로그인 401)."""
    user = v2_store.user_from_token(sc_v2_session)
    if user is None:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    return user


router = APIRouter(prefix="/api/library", tags=["library"])
mapper = GearMapper()

VALID_GEARS = ("guitar_rig", "ableton", "kurzweil")


class OverrideIn(BaseModel):
    module_order: int
    param_name: str
    user_value: str = Field(description="사용자가 현재 설정한 파라미터 값")


class SaveRequest(BaseModel):
    analysis: dict
    gear: str = "guitar_rig"
    overrides: List[OverrideIn] = Field(default_factory=list)
    recipe_memo: str = ""
    overwrite_recipe_id: Optional[int] = Field(default=None, description="지정 시 해당 사운드를 덮어씀")


class MemoRequest(BaseModel):
    memo: str = ""


class RecipeUpdateRequest(BaseModel):
    memo: str = ""
    overrides: List[OverrideIn] = Field(default_factory=list)


def _baseline_recipe(gear: str) -> dict:
    if gear not in VALID_GEARS:
        raise HTTPException(status_code=400, detail=f"지원하지 않는 장비입니다: {gear}")
    return asdict(mapper.generate_fuzz_recipe(gear))


def _overrides_payload(items: List[OverrideIn]) -> List[dict]:
    return [o.model_dump() for o in items]


@router.post("/save")
def save_to_library(req: SaveRequest, user: dict = Depends(require_library_user)):
    """분석 결과 + 사운드 레시피 + 사용자 수정값을 저장한다.

    AI 추천값(ai_value)은 클라이언트 입력이 아니라 서버에서 재생성한 기본 레시피를 기준으로 기록한다.
    """
    if not req.analysis.get("track_title") or not req.analysis.get("artist"):
        raise HTTPException(status_code=400, detail="분석 결과에 곡명/아티스트가 없습니다.")
    recipe = _baseline_recipe(req.gear)
    try:
        ids = repository.save_track_with_recipe(
            owner_user_id=user["id"],
            analysis=req.analysis,
            gear=req.gear,
            recipe=recipe,
            overrides=_overrides_payload(req.overrides),
            recipe_memo=req.recipe_memo,
            overwrite_recipe_id=req.overwrite_recipe_id,
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "success", **ids}


@router.get("/check-duplicate")
def check_duplicate(title: str, artist: str, gear: str, sound_id: str, user: dict = Depends(require_library_user)):
    """같은 곡·장비·사운드가 이미 저장되어 있는지 확인한다 (덮어쓰기 선택용)."""
    recipe_id = repository.find_recipe_id(user["id"], title, artist, gear, sound_id)
    return {"status": "success", "exists": recipe_id is not None, "recipe_id": recipe_id}


@router.get("")
def list_library(user: dict = Depends(require_library_user)):
    return {"status": "success", "tracks": repository.list_tracks(user["id"])}


@router.get("/export.xlsx")
def export_library(track_id: Optional[int] = None, user: dict = Depends(require_library_user)):
    """전체 라이브러리(또는 track_id 지정 시 해당 곡)를 3시트 xlsx로 내보낸다."""
    try:
        if track_id is not None:
            tracks = [repository.get_track(user["id"], track_id)]
        else:
            tracks = [repository.get_track(user["id"], t["id"]) for t in repository.list_tracks(user["id"])]
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

    content = build_library_workbook(tracks)
    filename = "soundcraft_library.xlsx" if track_id is None else f"soundcraft_track_{track_id}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{track_id}")
def get_library_item(track_id: int, user: dict = Depends(require_library_user)):
    try:
        return {"status": "success", "track": repository.get_track(user["id"], track_id)}
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/{track_id}/memo")
def update_track_memo(track_id: int, req: MemoRequest, user: dict = Depends(require_library_user)):
    try:
        repository.update_track_memo(user["id"], track_id, req.memo)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"status": "success"}


@router.put("/recipes/{recipe_id}")
def update_recipe(recipe_id: int, req: RecipeUpdateRequest, user: dict = Depends(require_library_user)):
    try:
        repository.update_recipe(user["id"], recipe_id, req.memo, _overrides_payload(req.overrides))
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "success"}


@router.delete("/recipes/{recipe_id}")
def delete_recipe(recipe_id: int, user: dict = Depends(require_library_user)):
    try:
        repository.delete_recipe(user["id"], recipe_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"status": "success"}


@router.delete("/{track_id}")
def delete_track(track_id: int, user: dict = Depends(require_library_user)):
    try:
        repository.delete_track(user["id"], track_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"status": "success"}
