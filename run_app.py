"""
SoundCraft 로컬 웹서버 실행 스크립트
실행: python run_app.py
기본 주소: http://127.0.0.1:8000 (포트는 환경변수 SOUNDCRAFT_PORT 로 변경 가능)
"""
import os
import uvicorn

if __name__ == "__main__":
    port = int(os.getenv("SOUNDCRAFT_PORT", "8000"))
    print("=" * 60)
    print("SoundCraft 로컬 서버를 시작합니다...")
    print("브라우저에서 아래 주소로 접속하세요:")
    print(f"http://127.0.0.1:{port}")
    print("=" * 60)
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=True)