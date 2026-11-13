from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from app.api.recipe import router as recipe_router
from app.api.search import router as search_router

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="SoundCraft MVP",
    description="음악 사운드 분석 및 개인 장비 사운드 구현 웹앱",
    version="0.4.0"
)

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

# 정적 파일 서빙 (HTML, CSS, JS)
static_dir = BASE_DIR / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
