import os
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent

def load_dotenv_file(filepath: Path) -> None:
    """간단한 .env 파서 (외부 의존성 없이 안정적 로드)"""
    if not filepath.exists():
        return
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k not in os.environ:
                    os.environ[k] = v

load_dotenv_file(BASE_DIR / ".env")

class Settings:
    PROJECT_NAME: str = "SoundLab"
    BASE_DIR: Path = BASE_DIR
    DATA_DIR: Path = BASE_DIR / "data"
    # 읽기 전용 데모 모드: 가입/로그인/저장/서버 키 AI 호출을 막고 DB에 쓰지 않는다 (Vercel 등 공개 데모용).
    READONLY: bool = os.getenv("SOUNDCRAFT_READONLY", "0").strip().lower() in ("1", "true", "yes")
    # 공개 배포 모드: 서버 AI 키를 쓰지 않는다. 가입/로그인/저장은 열려 있고, 모든 AI 호출은 사용자 본인 키로만 한다.
    # 로컬 실행(SOUNDCRAFT_PUBLIC 미설정)은 서버 키를 쓰는 유료 버전으로 본다.
    PUBLIC: bool = os.getenv("SOUNDCRAFT_PUBLIC", "0").strip().lower() in ("1", "true", "yes")
    
    # AI API Keys
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")

    # pickle 게이트웨이 (OpenAI 호환 API)
    PICKLE_API_KEY: Optional[str] = os.getenv("PICKLE_API_KEY")
    PICKLE_BASE_URL: str = os.getenv("PICKLE_BASE_URL", "https://llm.pcl.kr/v1")
    PICKLE_MODEL: str = os.getenv("PICKLE_MODEL", "anthropic/claude-haiku-5.5")
    
    # Active Provider (gemini, openai, anthropic, or mock)
    DEFAULT_PROVIDER: str = os.getenv("AI_PROVIDER", "gemini")

settings = Settings()
try:
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    # 읽기 전용 파일 시스템(예: Vercel)에서는 만들 수 없다.
    # 읽기 전용 모드이거나 Postgres(Neon) 백엔드이면 로컬 data/ 를 쓰지 않으므로 무시한다.
    if not settings.READONLY and os.getenv("SOUNDCRAFT_DB_BACKEND", "").strip().lower() != "postgres":
        raise
