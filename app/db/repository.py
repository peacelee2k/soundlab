"""라이브러리 사용 CRUD. 사용 주체(app/api/library.py)가 모든 호출에 owner_user_id 를 넘긴다.

모든 함수는 owner_user_id 로 소유자를 제한한다. 다른 사용자의 트랙은 존재하지 않는 것과 같이
NotFoundError 로 처리하여 존재 여부를 숨긴다.
"""
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.analysis_schema import to_v2
from app.db.database import get_connection


class NotFoundError(Exception):
    pass


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _find_module(recipe: Dict[str, Any], module_order: int) -> Optional[Dict[str, Any]]:
    for m in recipe.get("signal_chain", []):
        if m.get("order") == module_order:
            return m
    return None


def _find_param(recipe: Dict[str, Any], module_order: int, param_name: str) -> Optional[Dict[str, Any]]:
    module = _find_module(recipe, module_order)
    if module is None:
        return None
    for p in module.get("parameters", []):
        if p.get("name") == param_name:
            return p
    return None


def _normalize_overrides(recipe: Dict[str, Any], overrides: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """클라이언트가 보낸 수정값을 서버의 레시피 기준으로 검증하고 정규화한다.

    - ai_value, module_name, unit 은 서버 레시피에서 채운다 (클라이언트 값을 신뢰하지 않음).
    - 알 수 없는 모듈/파라미터, 빈 값은 ValueError.
    - 같은 파라미터가 여러 번 오면 첫 번째만 남긴다.
    - AI 기본값과 같은 값은 수정이 아니므로 저장하지 않는다.
    """
    normalized = []
    seen = set()
    for ov in overrides:
        module = _find_module(recipe, ov["module_order"])
        if module is None:
            raise ValueError(f"존재하지 않는 모듈 순서입니다: {ov['module_order']}")
        param = _find_param(recipe, ov["module_order"], ov["param_name"])
        if param is None:
            raise ValueError(f"존재하지 않는 파라미터입니다: {ov['param_name']}")
        user_value = str(ov["user_value"]).strip()
        if not user_value:
            raise ValueError(f"빈 값은 저장할 수 없습니다: {ov['param_name']}")

        key = (ov["module_order"], ov["param_name"])
        if key in seen:
            continue
        seen.add(key)

        ai_value = str(param.get("value", ""))
        if user_value == ai_value.strip():
            continue
        normalized.append({
            "module_order": ov["module_order"],
            "module_name": module.get("name", ""),
            "param_name": ov["param_name"],
            "ai_value": ai_value,
            "user_value": user_value,
            "unit": str(param.get("unit", "")),
        })
    return normalized


def _owned_track(conn, track_id: int, owner_user_id: int):
    """소유자 조건을 만족하는 트랙 행을 돌려준다. 없거나 남의 것이면 None."""
    return conn.execute(
        "SELECT * FROM tracks WHERE id=? AND owner_user_id=?", (track_id, owner_user_id)
    ).fetchone()


def find_recipe_id(owner_user_id: int, title: str, artist: str, gear: str, sound_id: str) -> Optional[int]:
    """같은 소유자의 같은 곡(제목+아티스트, 대소문자 무시)·장비·사운드 ID 레시피가 있으면 그 ID를 반환한다."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT r.id FROM saved_recipes r JOIN tracks t ON t.id = r.track_id "
            "WHERE t.owner_user_id=? AND LOWER(t.title)=LOWER(?) AND LOWER(t.artist)=LOWER(?) "
            "AND r.gear=? AND r.sound_id=? ORDER BY r.id DESC LIMIT 1",
            (owner_user_id, title, artist, gear, sound_id),
        ).fetchone()
    return row["id"] if row else None


def save_track_with_recipe(
    owner_user_id: int,
    analysis: Dict[str, Any],
    gear: str,
    recipe: Dict[str, Any],
    overrides: List[Dict[str, Any]],
    recipe_memo: str = "",
    overwrite_recipe_id: Optional[int] = None,
) -> Dict[str, int]:
    """분석 결과와 사운드 레시피를 저장한다.

    같은 소유자의 같은 곡(제목+아티스트, 대소문자 무시)이 이미 있으면 트랙을 재사용하고 분석 JSON을 갱신한다.
    다른 사용자의 같은 곡과는 섞이지 않는다.
    overwrite_recipe_id가 없으면 레시피를 새 행으로 추가하고, 있으면 해당 사운드의 메모와 수정값을 교체한다.
    """
    now = _now()
    analysis = to_v2(analysis)  # 새로 저장하는 분석은 v2 형태로 기록 (기존 행은 읽을 때 변환)
    title = analysis["track_title"]
    artist = analysis["artist"]
    overrides_norm = _normalize_overrides(recipe, overrides)

    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM tracks WHERE owner_user_id=? AND LOWER(title)=LOWER(?) AND LOWER(artist)=LOWER(?)",
            (owner_user_id, title, artist),
        ).fetchone()
        if row:
            track_id = row["id"]
            conn.execute(
                "UPDATE tracks SET analysis_json=?, release_year=?, genre=?, updated_at=? WHERE id=?",
                (json.dumps(analysis, ensure_ascii=False), analysis.get("release_year"),
                 analysis.get("genre"), now, track_id),
            )
        else:
            cur = conn.execute(
                "INSERT INTO tracks (owner_user_id, title, artist, release_year, genre, analysis_json, memo, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, '', ?, ?)",
                (owner_user_id, title, artist, analysis.get("release_year"), analysis.get("genre"),
                 json.dumps(analysis, ensure_ascii=False), now, now),
            )
            track_id = cur.lastrowid

        if overwrite_recipe_id is not None:
            owned = conn.execute(
                "SELECT id FROM saved_recipes WHERE id=? AND track_id=?", (overwrite_recipe_id, track_id)
            ).fetchone()
            if owned is None:
                raise NotFoundError(f"덮어쓸 사운드를 찾을 수 없습니다: {overwrite_recipe_id}")
            recipe_id = overwrite_recipe_id
            conn.execute(
                "UPDATE saved_recipes SET memo=?, ai_recipe_json=?, updated_at=? WHERE id=?",
                (recipe_memo, json.dumps(recipe, ensure_ascii=False), now, recipe_id),
            )
            conn.execute("DELETE FROM param_overrides WHERE recipe_id=?", (recipe_id,))
        else:
            cur = conn.execute(
                "INSERT INTO saved_recipes (track_id, gear, target_gear, sound_id, sound_name, ai_recipe_json, memo, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (track_id, gear, recipe["target_gear"], recipe["sound_id"], recipe["sound_name"],
                 json.dumps(recipe, ensure_ascii=False), recipe_memo, now, now),
            )
            recipe_id = cur.lastrowid
        _insert_overrides(conn, recipe_id, overrides_norm, now)

    return {"track_id": track_id, "recipe_id": recipe_id}


def _insert_overrides(conn, recipe_id: int, overrides: List[Dict[str, Any]], now: str) -> None:
    for ov in overrides:
        conn.execute(
            "INSERT INTO param_overrides (recipe_id, module_order, module_name, param_name, ai_value, user_value, unit, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (recipe_id, ov["module_order"], ov["module_name"], ov["param_name"],
             ov["ai_value"], ov["user_value"], ov["unit"], now),
        )


def list_tracks(owner_user_id: int) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT t.id, t.title, t.artist, t.release_year, t.genre, t.memo, t.created_at, t.updated_at, "
            "       (SELECT COUNT(*) FROM saved_recipes r WHERE r.track_id = t.id) AS recipe_count "
            "FROM tracks t WHERE t.owner_user_id=? ORDER BY t.updated_at DESC, t.id DESC",
            (owner_user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_track(owner_user_id: int, track_id: int) -> Dict[str, Any]:
    with get_connection() as conn:
        row = _owned_track(conn, track_id, owner_user_id)
        if row is None:
            raise NotFoundError(f"트랙을 찾을 수 없습니다: {track_id}")
        track = dict(row)
        track["analysis"] = to_v2(json.loads(track.pop("analysis_json")))  # v1 행도 읽을 때 v2로 변환
        track.pop("owner_user_id", None)

        recipe_rows = conn.execute(
            "SELECT * FROM saved_recipes WHERE track_id=? ORDER BY id", (track_id,)
        ).fetchall()
        recipes = []
        for rr in recipe_rows:
            rec = dict(rr)
            rec["ai_recipe"] = json.loads(rec.pop("ai_recipe_json"))
            rec["overrides"] = [dict(o) for o in conn.execute(
                "SELECT module_order, module_name, param_name, ai_value, user_value, unit "
                "FROM param_overrides WHERE recipe_id=? ORDER BY module_order, id",
                (rec["id"],),
            ).fetchall()]
            recipes.append(rec)
        track["recipes"] = recipes
    return track


def update_track_memo(owner_user_id: int, track_id: int, memo: str) -> None:
    with get_connection() as conn:
        if _owned_track(conn, track_id, owner_user_id) is None:
            raise NotFoundError(f"트랙을 찾을 수 없습니다: {track_id}")
        conn.execute("UPDATE tracks SET memo=?, updated_at=? WHERE id=?", (memo, _now(), track_id))


def _owned_recipe_track(conn, recipe_id: int, owner_user_id: int):
    """레시피가 속한 트랙이 소유자의 것이면 (레시피 행, 트랙 id) 를, 아니면 None 을 돌려준다."""
    return conn.execute(
        "SELECT r.ai_recipe_json, r.track_id FROM saved_recipes r JOIN tracks t ON t.id = r.track_id "
        "WHERE r.id=? AND t.owner_user_id=?",
        (recipe_id, owner_user_id),
    ).fetchone()


def update_recipe(owner_user_id: int, recipe_id: int, memo: str, overrides: List[Dict[str, Any]]) -> None:
    """사운드 메모와 사용자 수정값을 갱신한다 (수정값은 전체 교체)."""
    now = _now()
    with get_connection() as conn:
        row = _owned_recipe_track(conn, recipe_id, owner_user_id)
        if row is None:
            raise NotFoundError(f"레시피를 찾을 수 없습니다: {recipe_id}")
        recipe = json.loads(row["ai_recipe_json"])
        overrides_norm = _normalize_overrides(recipe, overrides)

        conn.execute(
            "UPDATE saved_recipes SET memo=?, updated_at=? WHERE id=?", (memo, now, recipe_id)
        )
        conn.execute("DELETE FROM param_overrides WHERE recipe_id=?", (recipe_id,))
        _insert_overrides(conn, recipe_id, overrides_norm, now)
        conn.execute("UPDATE tracks SET updated_at=? WHERE id=?", (now, row["track_id"]))


def delete_track(owner_user_id: int, track_id: int) -> None:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM tracks WHERE id=? AND owner_user_id=?", (track_id, owner_user_id))
        if cur.rowcount == 0:
            raise NotFoundError(f"트랙을 찾을 수 없습니다: {track_id}")


def delete_recipe(owner_user_id: int, recipe_id: int) -> None:
    with get_connection() as conn:
        if _owned_recipe_track(conn, recipe_id, owner_user_id) is None:
            raise NotFoundError(f"레시피를 찾을 수 없습니다: {recipe_id}")
        conn.execute("DELETE FROM saved_recipes WHERE id=?", (recipe_id,))
