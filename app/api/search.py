from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
from app.core.collector import MusicDataCollector
from app.core.analyzer import MusicAnalyzer
from app.core.models import MusicAnalysisResult

router = APIRouter(prefix="/api/search", tags=["search"])
collector = MusicDataCollector()
analyzer = MusicAnalyzer()

class SearchRequest(BaseModel):
    title: str
    artist: str
    api_key: Optional[str] = None
    provider: Optional[str] = None

@router.post("")
def search_and_analyze(req: SearchRequest):
    if not req.title.strip() or not req.artist.strip():
        raise HTTPException(status_code=400, detail="곡명과 아티스트명을 입력해야 합니다.")

    try:
        # 1. 팩트 데이터 직수집 (MusicBrainz & Wikipedia)
        ctx = collector.collect(req.title.strip(), req.artist.strip())

        # 2. 커스텀 API 키나 프로바이더가 있으면 해당 설정으로 분석 엔진 인스턴스화
        active_analyzer = analyzer
        if req.api_key or req.provider:
            active_analyzer = MusicAnalyzer(api_key=req.api_key, provider=req.provider)

        # 3. 5대 다차원 분석 및 대표 사운드 도출
        result = active_analyzer.analyze(ctx)

        return {
            "status": "success",
            "data": result.model_dump()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"음악 분석 중 오류 발생: {str(e)}")
