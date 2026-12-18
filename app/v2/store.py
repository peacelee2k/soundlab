"""v2 전용 저장소: 사용자, 세션, 사이트 설정(draft/published/history).

기존 테이블(tracks, saved_recipes, param_overrides)은 건드리지 않고
v2_ 접두사 테이블만 추가한다.
"""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from contextlib import contextmanager
from typing import Iterator

from app.db.database import get_connection as _raw_connection
from app.db.database import get_db_path

V2_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS v2_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS v2_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES v2_users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS v2_site_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    published_json TEXT NOT NULL,
    draft_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS v2_site_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_json TEXT NOT NULL,
    action TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS v2_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES v2_users(id) ON DELETE CASCADE,
    analysis_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS v2_server_ai_usage (
    user_id INTEGER NOT NULL REFERENCES v2_users(id) ON DELETE CASCADE,
    usage_date TEXT NOT NULL,
    kind TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, usage_date, kind)
);
"""

SESSION_DAYS = 14
PASSWORD_MIN_LEN = 8

# 서버 키(운영자 비용)를 쓰는 AI 호출의 로그인 사용자별 일일 한도.
# 사용자 본인 키를 쓰는 호출은 여기에 포함하지 않는다.
SERVER_AI_DAILY_LIMIT = int(os.getenv("SOUNDCRAFT_SERVER_AI_DAILY_LIMIT", "20"))


class DailyLimitExceeded(Exception):
    pass


def daily_limit_message() -> str:
    return (
        f"오늘 서버 AI 사용 한도({SERVER_AI_DAILY_LIMIT}회)에 도달했습니다. "
        "내일 다시 시도하거나, 내 API 키를 입력하면 바로 사용할 수 있습니다."
    )


def consume_server_ai(user_id: int, kind: str) -> None:
    """서버 키 AI 호출 1회를 기록한다. 한도를 넘으면 DailyLimitExceeded.
    날짜는 UTC 기준. 확인과 증가를 한 트랜잭션에서 처리해 동시 요청에도 상한을 넘지 않는다."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    conn = sqlite3.connect(str(get_db_path()), isolation_level=None)  # 수동 트랜잭션
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT count FROM v2_server_ai_usage WHERE user_id=? AND usage_date=? AND kind=?",
            (user_id, today, kind),
        ).fetchone()
        used = row["count"] if row else 0
        if used >= SERVER_AI_DAILY_LIMIT:
            conn.execute("ROLLBACK")
            raise DailyLimitExceeded(kind)
        conn.execute(
            "INSERT INTO v2_server_ai_usage (user_id, usage_date, kind, count) VALUES (?,?,?,1) "
            "ON CONFLICT(user_id, usage_date, kind) DO UPDATE SET count = count + 1",
            (user_id, today, kind),
        )
        conn.execute("COMMIT")
    except DailyLimitExceeded:
        raise
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def consume_server_ai_for_token(token: Optional[str], kind: str) -> None:
    """세션 토큰으로 사용자를 찾아 서버 키 호출 1회를 차감한다. 비로그인이면 아무것도 하지 않는다(호출 쪽에서 이미 막음)."""
    user = user_from_token(token)
    if user is None:
        return
    consume_server_ai(int(user["id"]), kind)

# 기본 사이트 설정: 핑크/민트 중심 팔레트. 편집 모드에서 이 값들을 바꾼다.
DEFAULT_CONFIG: Dict[str, Any] = {
    "theme": {
        "bg": "#fff8fa",
        "accent": "#ff7fa3",
        "accent2": "#5fcfb4",
        "text": "#2e2a33",
    },
    "texts": {
        "home.title": "무엇을 만들어 볼까요?",
        "home.subtitle": "음악을 탐색하고, 분석하고, 새로운 아이디어로 발전시키세요.",
        "home.placeholder": "곡명과 아티스트를 입력하거나, 찾고 싶은 사운드를 설명해 보세요",
        "home.cta": "검색 시작",
        "nav.search": "음악 검색",
        "nav.studio": "사운드 스튜디오",
        "nav.home": "홈",
        "search.title": "음악 검색",
        "search.subtitle": "곡명과 아티스트를 입력하면 음악 분석 영역별로 정리하고 근거를 함께 보여줍니다.",
        "search.button": "분석 시작",
        "search.empty": "아직 분석한 곡이 없습니다. 위에서 곡을 검색해 보세요.",
        "studio.title": "사운드 스튜디오",
        "studio.subtitle": "신호 체인 모듈을 고르고 노브로 값을 조정합니다. 값은 샘플 기준 가이드입니다.",
        "studio.button": "튜닝 제안 받기",
        "nav.library": "내 라이브러리",
        "library.title": "내 라이브러리",
        "library.subtitle": "저장한 곡과 사운드, 내가 바꾼 파라미터 값을 확인합니다.",
        "library.empty": "저장된 곡이 없습니다. 음악 검색에서 곡을 분석하고 스튜디오에서 저장해 보세요.",
    },
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


_schema_ready: set = set()


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """DB 경로가 바뀌어도(테스트 등) v2 스키마가 있도록 경로별로 한 번 보장한 뒤 연결한다."""
    key = str(get_db_path())
    if key not in _schema_ready:
        init_v2_schema()
        _schema_ready.add(key)
    with _raw_connection() as conn:
        yield conn


def init_v2_schema() -> None:
    with _raw_connection() as conn:
        conn.executescript(V2_SCHEMA_SQL)
        row = conn.execute("SELECT id FROM v2_site_config WHERE id = 1").fetchone()
        if row is None:
            blob = json.dumps(DEFAULT_CONFIG, ensure_ascii=False)
            conn.execute(
                "INSERT INTO v2_site_config (id, published_json, draft_json, updated_at) VALUES (1, ?, ?, ?)",
                (blob, blob, now_iso()),
            )


# ---------- 비밀번호 / 세션 ----------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1, dklen=32
    )
    return hmac.compare_digest(digest.hex(), digest_hex)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    conn.execute(
        "INSERT INTO v2_sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (_hash_token(token), user_id, expires.isoformat(timespec="seconds")),
    )
    return token


def user_from_token(token: Optional[str]) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    with get_connection() as conn:
        row = conn.execute(
            """SELECT u.id, u.email, u.display_name, u.is_admin, s.expires_at
               FROM v2_sessions s JOIN v2_users u ON u.id = s.user_id
               WHERE s.token_hash = ?""",
            (_hash_token(token),),
        ).fetchone()
        if row is None:
            return None
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            conn.execute("DELETE FROM v2_sessions WHERE token_hash = ?", (_hash_token(token),))
            return None
        return {
            "id": row["id"],
            "email": row["email"],
            "display_name": row["display_name"],
            "is_admin": bool(row["is_admin"]),
        }


def delete_session(token: Optional[str]) -> None:
    if not token:
        return
    with get_connection() as conn:
        conn.execute("DELETE FROM v2_sessions WHERE token_hash = ?", (_hash_token(token),))


# ---------- 사이트 설정 ----------

def get_site(which: str = "published") -> Dict[str, Any]:
    from app.config import settings
    if settings.READONLY:
        # 읽기 전용 데모: DB를 열지 않고 기본 설정을 돌려준다.
        return json.loads(json.dumps(DEFAULT_CONFIG, ensure_ascii=False))
    col = "published_json" if which == "published" else "draft_json"
    with get_connection() as conn:
        row = conn.execute(f"SELECT {col} AS blob FROM v2_site_config WHERE id = 1").fetchone()
    return json.loads(row["blob"])


def _get_both() -> Dict[str, str]:
    with get_connection() as conn:
        row = conn.execute("SELECT published_json, draft_json FROM v2_site_config WHERE id = 1").fetchone()
    return {"published": row["published_json"], "draft": row["draft_json"]}


def _snapshot(action: str, blob: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO v2_site_history (snapshot_json, action, created_at) VALUES (?, ?, ?)",
            (blob, action, now_iso()),
        )


def save_draft(config: Dict[str, Any]) -> Dict[str, Any]:
    blob = json.dumps(config, ensure_ascii=False)
    with get_connection() as conn:
        conn.execute(
            "UPDATE v2_site_config SET draft_json = ?, updated_at = ? WHERE id = 1",
            (blob, now_iso()),
        )
    return config


def publish() -> Dict[str, Any]:
    both = _get_both()
    _snapshot("publish(before)", both["published"])
    with get_connection() as conn:
        conn.execute(
            "UPDATE v2_site_config SET published_json = draft_json, updated_at = ? WHERE id = 1",
            (now_iso(),),
        )
    return get_site("published")


def discard_draft() -> Dict[str, Any]:
    with get_connection() as conn:
        conn.execute(
            "UPDATE v2_site_config SET draft_json = published_json, updated_at = ? WHERE id = 1",
            (now_iso(),),
        )
    return get_site("draft")


def list_history(limit: int = 30) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, action, created_at FROM v2_site_history ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def restore_history(history_id: int) -> Optional[Dict[str, Any]]:
    """선택한 이력 스냅샷을 draft로 불러온다 (게시 전까지 실제 화면에는 반영되지 않음)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT snapshot_json FROM v2_site_history WHERE id = ?", (history_id,)
        ).fetchone()
        if row is None:
            return None
        conn.execute(
            "UPDATE v2_site_config SET draft_json = ?, updated_at = ? WHERE id = 1",
            (row["snapshot_json"], now_iso()),
        )
    return get_site("draft")
