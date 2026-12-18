"""장비 등록 저장소 (계획 문서 5장).

- 공용 시드(3종)는 owner_user_id NULL, source = seed_verified 로 저장한다.
- 사용자 장비는 owner_user_id 로 소유자를 제한한다.
- to_whitelist(): 검증기가 쓰는 WHITELIST 와 같은 형태를 DB 에서 만든다.
  검증기 호출부(recipe_validator, recipe_generator)는 바꾸지 않는다.
"""
import json
from datetime import datetime
from typing import Any, Dict, Optional

from app.db.database import get_connection

SEED_SOURCE = "seed_verified"
SEED_EVIDENCE = {"spec": "seed_spec", "recipe": "seed_recipe", "estimated": "estimated"}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def seed_gears(whitelist: Dict[str, Dict[str, Dict[str, Any]]], labels: Dict[str, str]) -> int:
    """기존 WHITELIST 3종을 공용 시드로 넣는다. 이미 있으면 건너뛴다 (멱등).

    반환: 새로 추가된 장비 수.
    """
    now = _now()
    added = 0
    with get_connection() as conn:
        for gear_key, modules in whitelist.items():
            exists = conn.execute(
                "SELECT id FROM gear_profiles WHERE owner_user_id IS NULL AND gear_key=?", (gear_key,)
            ).fetchone()
            if exists:
                continue
            cur = conn.execute(
                "INSERT INTO gear_profiles (owner_user_id, gear_key, label, vendor, model, version, kind, source, created_at, updated_at) "
                "VALUES (NULL, ?, ?, '', '', '', 'seed', ?, ?, ?)",
                (gear_key, labels.get(gear_key, gear_key), SEED_SOURCE, now, now),
            )
            profile_id = cur.lastrowid
            for pos, (mname, mod) in enumerate(modules.items()):
                mcur = conn.execute(
                    "INSERT INTO gear_modules (profile_id, name, type_label, position) VALUES (?, ?, ?, ?)",
                    (profile_id, mname, mod.get("type", ""), pos),
                )
                module_id = mcur.lastrowid
                for pname, rule in mod["params"].items():
                    conn.execute(
                        "INSERT INTO gear_params (module_id, name, unit, min_value, max_value, enum_json, evidence, evidence_url, evidence_note) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL)",
                        (
                            module_id, pname, rule.get("unit", ""),
                            rule.get("min"), rule.get("max"),
                            json.dumps(rule["enum"], ensure_ascii=False) if rule.get("enum") else None,
                            SEED_EVIDENCE.get(rule.get("source", "spec"), "seed_spec"),
                        ),
                    )
            conn.execute(
                "INSERT INTO gear_sources (profile_id, title, url, retrieved_at) VALUES (?, ?, NULL, ?)",
                (profile_id, "docs/GEAR_SPECS.md (시드 이관)", now),
            )
            added += 1
    return added


def _profile_row(conn, gear_key: str, owner_user_id: Optional[int]):
    """소유자 장비 우선, 없으면 공용 시드."""
    if owner_user_id is not None:
        row = conn.execute(
            "SELECT * FROM gear_profiles WHERE owner_user_id=? AND gear_key=?", (owner_user_id, gear_key)
        ).fetchone()
        if row:
            return row
    return conn.execute(
        "SELECT * FROM gear_profiles WHERE owner_user_id IS NULL AND gear_key=?", (gear_key,)
    ).fetchone()


def to_whitelist(gear_key: str, owner_user_id: Optional[int] = None) -> Dict[str, Dict[str, Any]]:
    """검증기용 형태: {모듈명: {"type": ..., "params": {파라미터명: {unit, min, max, enum, source}}}}.

    장비가 없으면 빈 dict 를 돌려준다 (검증기는 미지원 장비로 거부한다).
    """
    with get_connection() as conn:
        profile = _profile_row(conn, gear_key, owner_user_id)
        if profile is None:
            return {}
        out: Dict[str, Dict[str, Any]] = {}
        for mod in conn.execute(
            "SELECT * FROM gear_modules WHERE profile_id=? ORDER BY position, id", (profile["id"],)
        ).fetchall():
            params = {}
            for p in conn.execute("SELECT * FROM gear_params WHERE module_id=? ORDER BY id", (mod["id"],)).fetchall():
                rule: Dict[str, Any] = {"unit": p["unit"], "source": _source_for_validator(p["evidence"])}
                if p["min_value"] is not None:
                    rule["min"] = p["min_value"]
                if p["max_value"] is not None:
                    rule["max"] = p["max_value"]
                if p["enum_json"]:
                    rule["enum"] = json.loads(p["enum_json"])
                params[p["name"]] = rule
            out[mod["name"]] = {"type": mod["type_label"], "params": params}
        return out


def _source_for_validator(evidence: str) -> str:
    # 검증기/프롬프트는 spec, recipe, estimated 를 구분한다. verified 는 spec 으로 취급한다.
    if evidence in ("seed_spec", "verified"):
        return "spec"
    if evidence == "seed_recipe":
        return "recipe"
    return "estimated"


def list_gear_keys(owner_user_id: Optional[int] = None) -> list:
    """사용자가 쓸 수 있는 장비 키 목록 (공용 + 소유자 것)."""
    with get_connection() as conn:
        if owner_user_id is None:
            rows = conn.execute("SELECT gear_key FROM gear_profiles WHERE owner_user_id IS NULL ORDER BY id").fetchall()
        else:
            rows = conn.execute(
                "SELECT gear_key FROM gear_profiles WHERE owner_user_id IS NULL OR owner_user_id=? ORDER BY id",
                (owner_user_id,),
            ).fetchall()
    seen, out = set(), []
    for r in rows:
        if r["gear_key"] not in seen:
            seen.add(r["gear_key"])
            out.append(r["gear_key"])
    return out
