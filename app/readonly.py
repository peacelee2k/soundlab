"""읽기 전용 데모 모드 가드.

SOUNDCRAFT_READONLY=1 이면 DB에 쓰거나 세션을 만들거나 서버 키를 쓰는 요청을 막는다.
가드는 미들웨어 한 곳에서만 검사한다. 허용/차단 목록을 이 파일에 모아 두어 검토하기 쉽게 한다.
"""
from typing import Optional, Tuple

from fastapi.responses import JSONResponse

READONLY_MESSAGE = "읽기 전용 데모입니다. 가입, 로그인, 저장 기능은 이 주소에서 사용할 수 없습니다."

# (메서드, 경로 접두사) 단위로 차단. 접두사는 정확히 일치하거나 그 아래 경로를 막는다.
_BLOCKED_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("*", "/api/library"),              # 라이브러리 전체 (저장, 조회, 메모, 삭제, 엑셀)
    ("POST", "/api/v2/auth/signup"),
    ("POST", "/api/v2/auth/login"),
    ("POST", "/api/v2/auth/logout"),
    ("PUT", "/api/v2/analysis"),        # 분석 세션 저장
    ("PUT", "/api/v2/site/draft"),
    ("POST", "/api/v2/site/publish"),
    ("POST", "/api/v2/site/discard"),
    ("POST", "/api/v2/site/history"),
    ("DELETE", "/api/gears"),           # 장비 삭제
    ("GET", "/api/gears"),              # 장비 목록은 로그인 전용 데이터
    # 장비 저장(POST /api/gears 정확히 일치)은 아래 EXACT 목록에서 차단한다.
    ("GET", "/api/v2/site/history"),
    ("GET", "/api/v2/analysis"),        # 로그인 세션 분석 조회
)
# 주의: GET /api/v2/auth/me 는 차단하지 않는다. 프론트가 로그인 여부를 확인하는 데 필요하다.


# 정확히 일치하는 경로만 차단 (접두사 매칭이 다른 허용 경로까지 막지 않도록)
_BLOCKED_EXACT: Tuple[Tuple[str, str], ...] = (
    ("POST", "/api/gears"),             # 장비 저장
)

# 아래 경로는 목록에서 막지 않고 핸들러가 "사용자 키일 때만" 허용한다.
#   POST /api/gears/research, POST /api/v2/recipe/generate, POST /api/search


def _is_blocked(method: str, path: str) -> bool:
    for m, exact in _BLOCKED_EXACT:
        if method == m and path == exact:
            return True
    for m, prefix in _BLOCKED_PREFIXES:
        if path != prefix and not path.startswith(prefix + "/") and not path.startswith(prefix + "?"):
            continue
        if m == "*" or m == method:
            return True
    return False


READONLY_SERVER_KEY_MESSAGE = (
    "읽기 전용 데모에서는 서버 AI 키를 쓸 수 없습니다. 화면의 '내 AI API 키 사용'에 키를 입력해 주세요."
)


def require_user_key_in_readonly(has_user_key: bool) -> None:
    """읽기 전용 모드에서 서버 키 경로를 막는다. 사용자 키 요청만 통과한다.
    호출 측은 HTTPException(403)으로 바꿔 던진다."""
    from app.config import settings
    if settings.READONLY and not has_user_key:
        raise PermissionError(READONLY_SERVER_KEY_MESSAGE)


def readonly_guard_response(method: str, path: str) -> Optional[JSONResponse]:
    if _is_blocked(method, path):
        return JSONResponse(status_code=403, content={"status": "error", "detail": READONLY_MESSAGE})
    return None