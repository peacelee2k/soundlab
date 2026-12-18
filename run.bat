@echo off
chcp 65001 > nul
set PYTHONUTF8=1
setlocal
cd /d "%~dp0"

echo ============================================================
echo  SoundCraft 실행
echo ============================================================

where python > nul 2>&1
if errorlevel 1 (
    echo [오류] Python을 찾을 수 없습니다. Python 3.10 이상을 설치한 뒤 다시 실행해 주세요.
    pause
    exit /b 1
)

python -c "import fastapi, uvicorn, openpyxl, requests" > nul 2>&1
if errorlevel 1 (
    echo 필요한 패키지를 설치합니다. 잠시 기다려 주세요...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [오류] 패키지 설치에 실패했습니다. 인터넷 연결을 확인해 주세요.
        pause
        exit /b 1
    )
)

if not exist ".env" (
    if exist ".env.example" (
        copy /y ".env.example" ".env" > nul
        echo .env 파일을 .env.example에서 생성했습니다. AI API 키가 필요하면 .env를 편집하세요.
    )
)

echo.
echo 브라우저에서 http://127.0.0.1:8000 으로 접속합니다.
echo 서버가 준비되면 브라우저가 자동으로 열립니다.
echo 종료하려면 이 창에서 Ctrl+C 를 누르세요.
echo.
rem 서버가 뜨기 전에 브라우저를 열면 접속 실패하므로 약 3초 뒤에 연다. (timeout 대신 ping 사용: 입력 리다이렉션 오류 회피)
start "" cmd /c "ping -n 4 127.0.0.1 > nul & start http://127.0.0.1:8000"
python run_app.py

pause
