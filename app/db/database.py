import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import settings
from app.db.models import SCHEMA_SQL


def get_db_path() -> Path:
    """DB 파일 경로. 환경변수 SOUNDCRAFT_DB_PATH로 재지정 가능 (테스트용)."""
    override = os.getenv("SOUNDCRAFT_DB_PATH")
    if override:
        return Path(override)
    return settings.DATA_DIR / "soundcraft.db"


def _migrate_owner_columns(conn: sqlite3.Connection) -> None:
    """tracks 에 소유자 컬럼(owner_user_id)을 추가한다 (추가형, 한 번만 실행).

    기존 행은 NULL 이며, NULL 행은 어떤 사용자에게도 보이지 않는다.
    saved_recipes 는 track_id 를 통해 소유자를 따르므로 컬럼을 추가하지 않는다.
    """
    cols = [row[1] for row in conn.execute("PRAGMA table_info(tracks)").fetchall()]
    if "owner_user_id" not in cols:
        conn.execute("ALTER TABLE tracks ADD COLUMN owner_user_id INTEGER")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_owner ON tracks (owner_user_id)")


def _init_postgres() -> None:
    """Postgres(Neon) 스키마 생성 (idempotent). 장비 테이블(gear_*)은 공개 데모 범위 밖이라 만들지 않는다."""
    from app.db import pg_adapter

    with pg_adapter.connect() as conn:
        conn.executescript(SCHEMA_SQL)
        # 기존 SQLite 마이그레이션과 같은 효과: tracks.owner_user_id 추가 (이미 있으면 무시)
        conn.execute("ALTER TABLE tracks ADD COLUMN IF NOT EXISTS owner_user_id INTEGER")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_owner ON tracks (owner_user_id)")


def init_db() -> None:
    """테이블이 없으면 생성 (idempotent)."""
    from app.db import pg_adapter

    if pg_adapter.backend() == "postgres":
        _init_postgres()
        return
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(SCHEMA_SQL)
        _migrate_owner_columns(conn)
        conn.commit()
    finally:
        conn.close()  # sqlite3의 with 문은 커넥션을 닫지 않으므로 명시적으로 닫는다 (Windows 파일 잠금 방지)
    _seed_gear_profiles()


def _seed_gear_profiles() -> None:
    """기존 3종 장비를 공용 시드로 넣는다 (멱등). 순환 import 를 피하려고 함수 안에서 불러온다."""
    from app.core.gear_whitelist import WHITELIST, GEAR_LABELS
    from app.db.gear_repo import seed_gears

    seed_gears(WHITELIST, GEAR_LABELS)


def insert_id(conn, sql: str, params=()) -> int:
    """INSERT 후 새 id 를 돌려준다. Postgres(RETURNING) / SQLite(lastrowid) 공통."""
    if hasattr(conn, "insert_returning_id"):
        return conn.insert_returning_id(sql, params)
    return conn.execute(sql, params).lastrowid


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """외래키 제약을 켠 커넥션. 정상 종료 시 commit, 예외 시 rollback 후 close.

    SOUNDCRAFT_DB_BACKEND=postgres 이면 Neon(Postgres) 어댑터를 쓴다 (공개 배포용).
    """
    from app.db import pg_adapter

    if pg_adapter.backend() == "postgres":
        with pg_adapter.connect() as pg_conn:
            yield pg_conn
        return

    conn = sqlite3.connect(str(get_db_path()))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
