import logging
from fastapi import APIRouter, Cookie, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.core.collector import MusicDataCollector, ExternalServiceError
from app.core.analyzer import MusicAnalyzer, AnalysisError
from app.core.analysis_schema import to_v2
from app.v2 import store as v2_store

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/search", tags=["search"])
collector = MusicDataCollector()

SUPPORTED_PROVIDERS = ("gemini", "openai", "anthropic", "pickle")
MIN_KEY_LEN = 8
MAX_KEY_LEN = 300


class SearchRequest(BaseModel):
    title: str
    artist: str
    # 사용자 자신의 키를 쓸 때만 함께 보낸다. 서버에 저장하지 않고 이 요청에만 사용한다.
    api_key: Optional[str] = None
    provider: Optional[str] = None


def _validate_ai_choice(req: SearchRequest, sc_v2_session: Optional[str]) -> Optional[str]:
    """AI 설정을 검사하고, 사용할 키(사용자 키 또는 None=서버 키)를 돌려준다.

    - 사용자 키: provider 와 함께 와야 하며 비로그인도 허용. 요청 본문에만 존재하고 저장하지 않는다.
    - 서버 키: 키를 보내지 않은 경우. 로그인한 사용자만 허용한다 (유료 호출 보호).
    """
    api_key = (req.api_key or "").strip()
    provider = (req.provider or "").strip().lower() or None

    if api_key:
        if provider is None:
            raise HTTPException(status_code=400, detail="API 키를 쓰려면 AI 제공자를 함께 선택해 주세요.")
        if provider not in SUPPORTED_PROVIDERS:
            raise HTTPException(status_code=400, detail="지원하지 않는 AI 제공자입니다.")
        if not (MIN_KEY_LEN <= len(api_key) <= MAX_KEY_LEN) or any(c.isspace() for c in api_key):
            raise HTTPException(status_code=400, detail="API 키 형식이 올바르지 않습니다.")
        return api_key  # provider 는 호출부에서 사용

    # 서버 키는 로컬 실행(유료 버전)에서만 쓴다. 공개 배포에서는 사용자 키만 가능하다.
    from app.readonly import server_key_allowed
    if not server_key_allowed():
        raise HTTPException(status_code=403, detail="공개 데모에서는 서버 AI 키를 쓸 수 없습니다. 내 API 키를 입력해 주세요.")
    if v2_store.user_from_token(sc_v2_session) is None:
        raise HTTPException(status_code=401, detail="서버 AI 키를 쓰려면 로그인이 필요합니다. 내 API 키를 입력하거나 로그인해 주세요.")
    if provider is not None and provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=400, detail="지원하지 않는 AI 제공자입니다.")
    return None


def _bare_context(title: str, artist: str):
    from app.core.collector import TrackContext
    return TrackContext(
        query_title=title, query_artist=artist,
        official_title=title, official_artist=artist,
        release_date=None, genres=[], facts=[], article_snippets=[], sources=[],
    )


@router.post("")
def search_and_analyze(req: SearchRequest, sc_v2_session: Optional[str] = Cookie(default=None)):
    if not req.title.strip() or not req.artist.strip():
        raise HTTPException(status_code=400, detail="곡명과 아티스트명을 입력해야 합니다.")

    # AI 설정 검사는 외부 수집보다 먼저 한다 (잘못된 요청에 유료/외부 호출을 하지 않도록)
    user_key = _validate_ai_choice(req, sc_v2_session)
    provider = (req.provider or "").strip().lower() or None

    # 자료 수집은 참고용이다. 실패해도 곡 이름과 아티스트만으로 AI가 분석한다.
    try:
        ctx = collector.collect(req.title.strip(), req.artist.strip())
    except Exception:
        ctx = _bare_context(req.title.strip(), req.artist.strip())

    # 서버 키 사용: 로그인 사용자별 일일 한도 차감. 바깥 try 밖에서 해야 429가 500으로 바뀌지 않는다.
    if not user_key:
        try:
            v2_store.consume_server_ai_for_token(sc_v2_session, "analysis")
        except v2_store.DailyLimitExceeded:
            raise HTTPException(status_code=429, detail=v2_store.daily_limit_message())

    try:
        # 2. 사용자 키가 있으면 그 키로, 없으면 서버 키(로그인 사용자만)로 분석
        if user_key:
            active_analyzer = MusicAnalyzer(api_key=user_key, provider=provider)
        else:
            active_analyzer = MusicAnalyzer(provider=provider)

        # 3. 다차원 분석 및 대표 사운드 도출
        result = active_analyzer.analyze(ctx)

        return {
            "status": "success",
            "data": to_v2(result.model_dump())
        }
    except AnalysisError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception:
        logger.exception("곡 분석 중 예외 발생 (provider=%s, user_key=%s)", provider, bool(user_key))
        raise HTTPException(status_code=500, detail="곡 분석 중 문제가 발생했습니다. 잠시 후 다시 시도해 주세요.")