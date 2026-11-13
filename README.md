# 🎵 SoundCraft MVP

> **음악의 특징을 분석하고, 내가 가진 악기·DAW·플러그인으로 원하는 사운드를 직접 구현할 수 있도록 돕는 개인용 웹앱**

---

## 📌 1. 프로젝트 개요 및 핵심 기능

SoundCraft는 음악을 듣고 특정 악기의 매력적인 사운드(예: 거친 그런지 퍼즈 기타, 80년대 신스 브라스 등)를 재현하고 싶을 때, 사용자가 실제 보유한 기본 장비(무료/라이트 버전)의 파라미터를 정확히 조작할 수 있도록 돕는 지능형 웹 애플리케이션입니다.

### 🌟 핵심 기능
1. **음악 검색 및 5대 다차원 분석**:
   - 곡명과 아티스트를 입력하면 **MusicBrainz** 및 **Wikipedia**에서 공식 메타데이터(프로듀서, 스튜디오, 발매일 등)를 실시간 직수집합니다.
   - **화성(Harmony), 리듬(Rhythm), 악기(Instrument), 사운드(Sound Texture), 프로덕션(Production)**을 분석합니다.
   - 확인된 사실(`[FACT]`), 음악 이론/관행 기반 AI 추정(`[INFERRED]`), 미확인(`[UNVERIFIED]`)을 명확히 구분 표기합니다.
2. **대표 사운드(Key Sounds) 추출**:
   - 트랙의 시그니처 톤을 담당하는 대표 사운드(예: 코러스 퍼즈 일렉트릭 기타)를 자동 도출합니다.
3. **내 장비 맞춤 사운드 구현 레시피**:
   - **Guitar Rig 7 Player (무료 버전)**: 유료 모델링 대신 Skreamer 오버드라이브로 Jump(JCM800) 진공관 앰프를 푸시하여 두터운 퍼즈 사운드 합성
   - **Ableton Live 12 Lite**: 내장 `Saturator`(Sinoid Fold 커브) + `Auto Filter`(5.2kHz LP)로 하드웨어 Fuzz와 캐비닛 롤오프 에뮬레이션
   - **Kurzweil PC3**: 내장 롬 기타(#169) + KDFX `Parametric Overdrive` + 물리 슬라이더 1~4번 실시간 매핑
4. **시각적인 따라 만들기 UI (Visual Walkthrough)**:
   - 복잡한 줄글 대신 **Step 1~5 신호 체인 블록**과 **270도 회전 SVG 오디오 노브**로 직관적 가이드 제공
   - 노브/파라미터 클릭 시 [기능, 목적, 소리의 변화, 조절 팁]을 보여주는 **파라미터 인스펙터** 탑재
   - 실제 소프트웨어 화면과 혼동되지 않도록 `[설명용 인터랙티브 가이드 다이어그램]` 배지 명시
5. **원클릭 사운드 피드백 튜닝 (Smart Tuning Assistant)**:
   - "소리가 너무 날카로워요", "저음이 뭉개져요", "서스테인이 부족해요", "공간감이 부족해요" 버튼 클릭 시 화면의 노브가 실시간으로 자동 보정 회전

---

## 🏗️ 2. 기술 스택 및 구조

- **백엔드**: Python 3.14 + FastAPI + Uvicorn
- **프런트엔드**: HTML5 + Vanilla JS + CSS3 (다크 스튜디오 랙 테마, SVG 오디오 노브)
- **데이터 크롤링**: MusicBrainz REST API + Wikipedia API (검색엔진 경유 차단 회피 직수집 파이프라인)
- **AI 멀티 브리지**: Google Gemini, OpenAI, Anthropic Claude 지원 (+ 오프라인 팩트 기반 정밀 분석 엔진 내장)
- **테스트 & 자동화**: Python Playwright (Google Chrome 채널 E2E 자동화)
- **형상 관리**: Git (`main` 브랜치)

### 폴더 구조
```text
C:\Antigravity\261113\
├── app/
│   ├── main.py                # FastAPI 웹 애플리케이션 진입점
│   ├── config.py              # 환경 설정 및 API 키 로더
│   ├── api/
│   │   ├── search.py          # 음악 검색 & 5대 분석 API
│   │   └── recipe.py          # 사운드 레시피 & 실시간 튜닝 API
│   ├── core/
│   │   ├── collector.py       # 비차단 팩트 수집기 (MusicBrainz & Wikipedia)
│   │   ├── analyzer.py        # 멀티 LLM 브리지 및 5대 분석 엔진
│   │   ├── gear_mapper.py     # 3대 장비 레시피 생성 및 피드백 튜닝 엔진
│   │   └── models.py          # Pydantic 데이터 모델
│   └── static/                # 웹 프런트엔드 리소스
│       ├── index.html         # 통합 웹앱 단일 페이지 (SPA)
│       ├── css/style.css      # 스튜디오 랙 디자인
│       └── js/
│           ├── knob.js        # 인터랙티브 SVG 오디오 노브 컴포넌트
│           └── app.js         # 프런트엔드 비동기 통신 및 조작 스크립트
├── docs/
│   ├── PROJECT_PLAN.md        # 프로젝트 전체 기획서
│   └── GEAR_SPECS.md          # 3대 장비 허용 기능 화이트리스트 명세
├── worklogs/
│   └── 2026-11-13/            # 일자별 작업 일지 및 검증 결과 보고서
│       ├── worklog.md         # 0~4단계 누적 작업 일지
│       ├── test_results_phase1.md # 1단계 테스트 결과
│       ├── test_results_phase2.md # 2단계 테스트 결과
│       ├── test_results_phase3.md # 3단계 테스트 결과
│       └── test_results_phase4.md # 4단계 테스트 결과
├── tests/
│   ├── test_analyzer.py       # 음악 분석 단위 테스트
│   ├── test_gear_mapper.py    # 장비 매퍼 단위 테스트
│   ├── test_ui.py             # 시각 UI E2E 테스트
│   └── test_integration.py    # 전체 통합 E2E 테스트
├── PROJECT_HANDOFF.md         # 작업 상태 인수인계 문서
├── README.md                  # 본 문서
├── run_app.py                 # 웹앱 원클릭 실행 스크립트
├── main_cli.py                # CLI 실행 스크립트
├── .env.example               # 환경변수 템플릿
└── .gitignore                 # Git 제외 설정
```

---

## 🚀 3. 빠른 시작 가이드 (Getting Started)

### 3.1 웹앱 실행 (권장)
터미널에서 아래 명령을 실행합니다:
```bash
python run_app.py
```
실행 후 웹 브라우저에서 아래 주소로 접속합니다:
👉 **`http://127.0.0.1:8000`**

- 상단 검색창에 곡명과 아티스트를 입력하거나, **빠른 테스트 샘플 칩(Nirvana, A-ha, Michael Jackson)**을 클릭하면 즉시 분석 결과가 표시됩니다.
- 대표 사운드 카드에서 **`[🎛️ 내 장비로 사운드 구현하기]`**를 클릭하면 노브 조작 랙이 열립니다.

### 3.2 CLI 터미널 모드로 실행
```bash
# 1. 특정 곡 음악 분석 실행
python main_cli.py --title "Smells Like Teen Spirit" --artist "Nirvana"

# 2. 특정 장비의 퍼즈 기타 레시피 확인
python main_cli.py --recipe fuzz --gear guitar_rig

# 3. 피드백 튜닝 적용 결과 확인
python main_cli.py --recipe fuzz --gear guitar_rig --feedback too_harsh
```

---

## ⚙️ 4. 환경 변수 설정 (`.env`)

SoundCraft는 자체 내장된 정밀 휴리스틱 엔진 덕분에 **외부 API 키가 없어도 모든 분석과 사운드 레시피 기능이 100% 정상 작동**합니다.  
원하는 경우 외부 LLM API(Gemini, OpenAI, Claude)를 연동할 수 있습니다:

1. `.env.example` 파일을 복사하여 `.env` 파일을 생성합니다.
2. 사용할 제공자의 API 키를 입력합니다:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   OPENAI_API_KEY=your_openai_api_key_here
   ANTHROPIC_API_KEY=your_anthropic_api_key_here
   AI_PROVIDER=gemini
   ```
> ⚠️ **주의:** `.env` 파일은 사용자 고유의 비밀키가 포함되므로 Git 저장소에 커밋하거나 외부에 업로드하지 마십시오 (`.gitignore`에 등록됨).

---

## 🧪 5. 자동화 테스트 실행

```bash
# 1. 1단계 음악 분석 단위 테스트
python tests/test_analyzer.py

# 2. 2단계 장비 매퍼 단위 테스트
python tests/test_gear_mapper.py

# 3. 3단계 웹 UI E2E 테스트 (Playwright)
python tests/test_ui.py

# 4. 4단계 검색-구현 전체 통합 E2E 테스트
python tests/test_integration.py
```
