from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from app.api.recipe import router as recipe_router
from app.api.search import router as search_router
from app.api.library import router as library_router
from app.api.gears import router as gears_router
from app.config import settings
from app.db.database import init_db
from app.readonly import readonly_guard_response
from app.v2.api import router as v2_router
from app.v2.store import init_v2_schema

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="SoundLab MVP",
    description="소리 분석 및 사운드 재현 가이드 생성 서비스",
    version="0.4.0"
)


@app.middleware("http")
async def readonly_guard(request, call_next):
    # DB를 쓸 수 없는 읽기 전용 환경(SOUNDCRAFT_READONLY)에서만 쓰기, 세션, 저장 경로를 막는다.
    if settings.READONLY:
        blocked = readonly_guard_response(request.method, request.url.path)
        if blocked is not None:
            return blocked
    return await call_next(request)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 라우터 등록
app.include_router(recipe_router)
app.include_router(search_router)
app.include_router(library_router)
app.include_router(gears_router)
app.include_router(v2_router)

if not settings.READONLY:
    # 읽기 전용 데모(Vercel 등)에서는 DB를 만들거나 쓰지 않는다.
    init_db()
    init_v2_schema()

# v2 정적 파일 (/v2). 반드시 "/" 마운트보다 먼저 등록해야 한다. 그렇지 않으면 "/"가 /v2 요청을 가로챈다.
static_v2_dir = BASE_DIR / "static_v2"
static_v2_dir.mkdir(parents=True, exist_ok=True)
app.mount("/v2", StaticFiles(directory=str(static_v2_dir), html=True), name="static_v2")

# 루트(/)는 v2 메인 화면 (static_v2). 레거시 화면(app/static)은 v2 교체 후 제거했다.
app.mount("/", StaticFiles(directory=str(static_v2_dir), html=True), name="static_root_v2")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
