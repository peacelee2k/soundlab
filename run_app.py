"""
SoundCraft 웹앱 로컬 서버 실행기
실행: python run_app.py
접속: http://127.0.0.1:8000
"""
import uvicorn

if __name__ == "__main__":
    print("=" * 60)
    print("🚀 SoundCraft 로컬 웹서버를 시작합니다...")
    print("🌐 브라우저에서 아래 주소로 접속하세요:")
    print("👉 http://127.0.0.1:8000")
    print("=" * 60)
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
