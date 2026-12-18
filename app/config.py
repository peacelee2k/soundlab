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
    PROJECT_NAME: str = "SoundCraft"
    BASE_DIR: Path = BASE_DIR
    DATA_DIR: Path = BASE_DIR / "data"
    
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
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
