"""공개 배포 모드 가드.

SOUNDCRAFT_PUBLIC=1 (공개 데모 주소):
- 가입, 로그인, 저장, 라이브러리, 장비 등록을 허용한다. 저장은 DB 파일이 있을 때만 의미가 있다.
- 서버 AI 키를 쓰는 모든 경로를 막는다. AI 호출은 사용자 본인 키로만 한다.

SOUNDCRAFT_READONLY=1 (DB를 쓸 수 없는 환경, 예: Vercel 파일 시스템):
- DB에 쓰는 요청을 막는다. 가입, 로그인, 저장, 라이브러리가 해당한다.
- 서버 AI 키도 막는다.

로컬 실행(두 플래그 모두 없음): 서버 키를 쓰는 유료 버전으로 보고 전부 허용한다.
"""
from typing import Optional, Tuple

from fastapi.responses import JSONResponse

READONLY_MESSAGE = "이 주소는 읽기 전용입니다. 가입, 로그인, 저장 기능은 로컬 실행에서만 사용할 수 있습니다."
PUBLIC_SERVER_KEY_MESSAGE = (
    "공개 데모에서는 서버 AI 키를 쓸 수 없습니다. 화면의 '내 AI API 키 사용'에 본인 키를 입력해 주세요."
)
READONLY_SERVER_KEY_MESSAGE = PUBLIC_SERVER_KEY_MESSAGE

# DB 쓰기가 필요한 경로. READONLY 일 때만 막는다 (PUBLIC 에서는 DB가 있으므로 허용).
_DB_BLOCKED_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("*", "/api/library"),
    ("POST", "/api/v2/auth/signup"),
    ("POST", "/api/v2/auth/login"),
    ("POST", "/api/v2/auth/logout"),
    ("PUT", "/api/v2/analysis"),
    ("GET", "/api/v2/analysis"),
    ("PUT", "/api/v2/site/draft"),
    ("POST", "/api/v2/site/publish"),
    ("POST", "/api/v2/site/discard"),
    ("POST", "/api/v2/site/history"),
    ("GET", "/api/v2/site/history"),
    ("DELETE", "/api/gears"),
    ("GET", "/api/gears"),
)
_DB_BLOCKED_EXACT: Tuple[Tuple[str, str], ...] = (
    ("POST", "/api/gears"),
)
# 주의: GET /api/v2/auth/me 는 차단하지 않는다. 프론트가 로그인 여부를 확인하는 데 필요하다.


def _matches(method: str, path: str, table_exact, table_prefix) -> bool:
    for m, exact in table_exact:
        if method == m and path == exact:
            return True
    for m, prefix in table_prefix:
        if path != prefix and not path.startswith(prefix + "/") and not path.startswith(prefix + "?"):
            continue
        if m == "*" or m == method:
            return True
    return False


# Postgres(Neon) 백엔드에는 장비 테이블(gear_*)이 없다. 공개 배포에서도 장비 경로는 막는다.
_GEAR_PREFIX = ("*", "/api/gears")


def _db_path_blocked(method: str, path: str) -> bool:
    from app.config import settings
    from app.db import pg_adapter

    if settings.READONLY:
        return _matches(method, path, _DB_BLOCKED_EXACT, _DB_BLOCKED_PREFIXES)
    if pg_adapter.backend() == "postgres":
        return _matches(method, path, (), (_GEAR_PREFIX,))
    return False


def server_key_allowed() -> bool:
    """서버 AI 키를 써도 되는지. 공개 배포와 읽기 전용에서는 항상 False.
    로컬 실행만 True. 서버 키 사용 시 로그인 확인은 호출부에서 따로 한다."""
    from app.config import settings
    return not (settings.PUBLIC or settings.READONLY)


def require_user_key_in_readonly(has_user_key: bool) -> None:
    """서버 AI 키 경로를 막는다. 사용자 키 요청은 통과한다.
    호출 측은 PermissionError 를 HTTPException(403)으로 바꿔 던진다."""
    if not has_user_key and not server_key_allowed():
        raise PermissionError(PUBLIC_SERVER_KEY_MESSAGE)


def readonly_guard_response(method: str, path: str) -> Optional[JSONResponse]:
    if _db_path_blocked(method, path):
        return JSONResponse(status_code=403, content={"status": "error", "detail": READONLY_MESSAGE})
    return None
