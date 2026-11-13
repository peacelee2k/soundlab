# 🎵 음악 사운드 분석 및 개인 장비 구현 웹앱 (SoundCraft MVP) 개발 기획서

> **문서 버전:** 1.0.0  
> **작성일:** 2026-11-13  
> **프로젝트 루트:** `C:\Antigravity\261113`  
> **문서 상태:** 0단계 검토용 (사용자 승인 대기)

---

## 1. 프로젝트 개요 및 목표

### 1.1 배경 및 목적
음악을 듣고 그 곡의 매력적인 사운드(예: 기타 톤, 신디사이저 패치, 드럼 질감)를 자신의 작업 환경에서 재현하고 싶을 때, 고가의 하드웨어나 원곡 전용 플러그인이 없더라도 **사용자가 보유한 기본 장비(DAW, 신디사이저, 무료 플러그인)**의 파라미터를 정확히 조작하여 유사한 사운드를 만들어낼 수 있도록 돕는 로컬 기반 지능형 가이드 웹앱을 개발합니다.

### 1.2 핵심 가치 (Core Values)
1. **신뢰성 (Fact vs Inference Separation):** 확인된 공식 사실(크레딧, 실제 녹음 장비, 키/템포 등)과 AI의 청각적 추정/해석을 엄격히 구분 표기.
2. **현실적 접근성 (Feasible Gear Mapping):** 사용자가 실제 보유한 장비의 기능 및 무료 버전 한계 내에서 실행 가능한 구체적 세팅값 제공.
3. **시각적 직관성 (Visual Parameter Walkthrough):** 복잡한 텍스트 대신 노브/슬라이더 조작 가이드와 피드백 기반 미세 조정 기능 제공.
4. **개인 자산화 (Personal Reference Library & Excel):** 분석 결과와 사운드 레시피를 로컬 DB에 영구 보관하고 엑셀(`.xlsx`)로 내보내어 관리.

### 1.3 기본 지원 사용자 장비 스펙 규격
- **DAW:** Ableton Live 12 Lite (최대 8트랙, Drift, Simpler, Auto Filter, Chorus-Ensemble, Saturator, EQ Eight, Delay, Reverb 등 지원)
- **하드웨어 신스/건반:** Kurzweil PC3 (V.A.S.T. 신시사이징 엔진, KB3 오르간, VA1 아날로그 오실레이터, KDFX 멀티이펙터)
- **기타/베이스 이펙트:** Native Instruments Guitar Rig 7 Player (무료 버전 - Jump 앰프 헤드, Matched Cabinet, Skreamer 오버드라이브, Delay Man, Studio Reverb, Solid EQ 등)

---

## 2. 기술 스택 선정 및 타당성 분석

| 영역 | 선정 기술 | 대안 기술 | 선정 이유 및 장단점 |
| :--- | :--- | :--- | :--- |
| **프런트엔드** | **HTML5 + Tailwind CSS + Vanilla JS** (단일 페이지 SPA 형태) | React / Vue SPA 빌드 체인 | **이유:** 로컬 실행형 시제품으로서 복잡한 번들러(`npm run build`) 의존성 없이 즉각 로드 가능하며, 노브/슬라이더 UI와 이펙트 체인 시각화를 가볍고 빠르게 조작할 수 있음. |
| **백엔드** | **Python 3.14 + FastAPI** (Uvicorn 구동) | Flask / Django | **이유:** Python 환경에 이미 Playwright, Pandas, OpenPyXL이 구비되어 있으며, FastAPI는 비동기 처리, 명확한 Pydantic 타입 검증, OpenAPI 문서 자동 생성을 지원하여 AI 및 크롤러 백엔드에 최적화됨. |
| **데이터베이스** | **SQLite3** (Python 내장) | PostgreSQL / MySQL | **이유:** 별도 DB 서버 설치 불필요, 로컬 단일 파일(`data/soundcraft.db`)로 관리되어 백업과 복원이 극도로 용이함. |
| **데이터 크롤링** | **Playwright (Python) + Chrome** | vercel-labs/agent-browser, Selenium | **이유:** 0단계 환경 점검 결과 시스템의 Device Guard 보안 정책으로 인해 agent-browser 바이너리가 차단됨. 반면 Python Playwright(Chrome 채널)는 완벽히 정상 구동되며 헤드리스 제어 및 신뢰 사이트 데이터 추출이 입증됨. |
| **AI LLM 엔진** | **다중 LLM API 브리지** (사용자 입력 키) | 단일 고정 모델 | **이유:** 사용자가 보유한 API Key(Gemini, OpenAI, Anthropic 중 선택)를 웹앱 설정창에서 직접 입력하여 동작하도록 유연한 어댑터 패턴 적용. |
| **엑셀 정리/내보내기** | **openpyxl / pandas** | csv 단순 출력 | **이유:** 서식(헤더 스타일, 열 너비 자동 조정, 카테고리별 시트 분리)이 적용된 정규 `.xlsx` 파일 자동 생성 지원. |
| **버전 관리** | **Git** | - | 기능 단위 커밋 및 이전 버전 복원 안전망 확보. |

---

## 3. 시스템 아키텍처 및 데이터 흐름

```mermaid
flowchart TD
    User["사용자 (웹 브라우저 UI)"] -->|1. 곡명 & 아티스트 검색 요청| WebUI["프런트엔드 (Single Page Webapp)"]
    
    subgraph Backend ["FastAPI 로컬 서버 (Python)"]
        API["API Router"]
        Crawler["정보 수집기 (Playwright / Direct APIs)"]
        Analyzer["음악 분석 및 검증 엔진"]
        Mapper["장비 사운드 매핑 엔진"]
        DBMgr["데이터베이스 매니저 (SQLite3)"]
        ExcelGen["엑셀 레포트 생성기 (openpyxl)"]
    end
    
    subgraph ExternalSources ["외부 검증 데이터 소스 (비캡차 직수집)"]
        MB["MusicBrainz API (메타데이터/발매/참여)"]
        Wiki["Wikipedia / Discogs (공식 크레딧/장비)"]
        SOS["Sound On Sound / Web Articles (프로덕션 분석)"]
    end
    
    WebUI --> API
    API --> Crawler
    Crawler --> ExternalSources
    Crawler -->|수집된 팩트 데이터| Analyzer
    API -->|LLM API 호출 (사용자 API 키)| Analyzer
    Analyzer -->|사실과 추정 구분| Mapper
    Mapper -->|Live 12 Lite / PC3 / GR7 Player 맞춤 파라미터| API
    API --> DBMgr
    API --> ExcelGen
    DBMgr -->|로컬 파일 저장| DB[(soundcraft.db)]
    ExcelGen -->|엑셀 파일 다운로드| User
    API -->|최종 분석 & 시각적 조작 가이드| WebUI
```

---

## 4. 폴더 및 디렉터리 구조

프로젝트 루트(`C:\Antigravity\261113`)를 기준으로 다음과 같이 체계적으로 구성합니다:

```text
C:\Antigravity\261113\
├── .git/                      # Git 버전 관리 디렉터리
├── .gitignore                 # 버전 관리 제외 규칙
├── README.md                  # 프로젝트 안내 및 실행 가이드
├── docs/                      # 기획서 및 기술 명세서
│   ├── PROJECT_PLAN.md        # [본 문서] 전체 개발 기획서
│   └── GEAR_SPECS.md          # 3대 기본 장비(Live Lite, PC3, GR7) 기능 상세 명세
├── worklogs/                  # 날짜별 작업 일지
│   └── 2026-11-13/            # 2026-11-13 작업 계획, 검증 결과, 변경 사항
│       └── worklog.md
├── app/                       # 애플리케이션 소스코드 (단일 위치 관리)
│   ├── main.py                # FastAPI 엔트리포인트
│   ├── config.py              # 앱 설정 및 사용자 API 키 관리
│   ├── api/                   # REST API 엔드포인트
│   │   ├── search.py          # 곡 검색 및 음악 분석 API
│   │   ├── recipe.py          # 사운드 구현 및 파라미터 조정 API
│   │   ├── library.py         # 레퍼런스 저장/조회/수정 API
│   │   └── export.py          # 엑셀 내보내기 API
│   ├── core/                  # 핵심 비즈니스 로직
│   │   ├── collector.py       # Playwright 기반 직수집 크롤러
│   │   ├── analyzer.py        # LLM 연동 및 팩트/추정 분리 엔진
│   │   ├── gear_mapper.py     # Ableton/PC3/GR7 파라미터 매핑 엔진
│   │   └── excel_exporter.py  # openpyxl 기반 엑셀 빌더
│   ├── db/                    # SQLite 데이터 모델 및 저장소
│   │   ├── database.py        # DB 세션 및 연결 설정
│   │   └── models.py          # 트랙, 사운드, 레시피, 사용자 메모 테이블 정의
│   └── static/                # 웹 프런트엔드 정적 파일
│       ├── index.html         # 메인 웹앱 단일 페이지
│       ├── css/               # 스타일시트 (Tailwind CSS 기반)
│       ├── js/                # 인터랙티브 스크립트 (노브/체인 UI 컴포넌트)
│       └── assets/            # 다이어그램 및 아이콘
├── tests/                     # 단위 및 통합 테스트
│   ├── test_collector.py      # 크롤러 수집 검증
│   ├── test_mapper.py         # 장비 매핑 파라미터 검증
│   └── test_api.py            # API 엔드포인트 검증
└── data/                      # 로컬 데이터 저장소 (Git 제외)
    ├── soundcraft.db          # SQLite DB 파일
    └── exports/               # 생성된 엑셀 파일 보관 폴더
```

---

## 5. 기능별 상세 요구사항 및 설계

### 5.1 음악 검색 및 다차원 분석
- **입력:** 곡명(Song Title) + 아티스트(Artist) + (선택) 발매 연도 또는 버전
- **5대 음악 분석 차원:**
  1. **화성 (Harmony):** 조성(Key), 대표 코드 진행(Progression), 조옮김(Modulation), 텐션 특성
  2. **리듬 (Rhythm):** 템포(BPM), 박자(Time Signature), 그루브(Swing/Straight), 드럼 비트 패턴
  3. **악기 구성 (Instruments):** 메인/서브 악기 목록, 레이어링 구조, 보컬 특성
  4. **사운드 질감 (Sound Texture):** 음색 톤(Dark/Bright), 다이내믹스, 배음/디스토션, 공간감
  5. **프로덕션 (Production):** 믹싱 밸런스, 패닝(Panning), 시대적 마스터링 특징, 특수 효과
- **신뢰성 표시 규칙 (엄격 적용):**
  - `[FACT (검증된 사실)]`: 공식 크레딧, 신뢰 매체 인터뷰, 등록 메타데이터 (출처 URL 표기)
  - `[INFERRED (AI 추정)]`: 음악 이론 및 음향 특성에 기반한 AI의 분석/해석 (근거 제시)
  - `[UNVERIFIED (미확인)]`: 데이터가 부족하거나 음원 청취 없이 확정할 수 없는 항목 (임의 날조 금지)

### 5.2 대표 사운드 분석 (Key Sound Analysis)
- 곡의 아이덴티티를 결정짓는 핵심 사운드 1~3개 자동 선정 (예: *Smells Like Teen Spirit의 코러스 퍼즈 기타*, *A-ha의 Take On Me 메인 리프 신스*)
- 분석 항목: 기본 음색(Timbre), 연주 기법(Playing Style), 믹스 내 역할(Mix Role), 적용된 핵심 이펙트(Key FX)

### 5.3 사용자 보유 장비 매핑 (Gear Recipe Generator)
- 원곡의 실제 장비(Original Gear)와 대체 구현 장비(Target Gear)를 대조표 형태로 제시
- **장비별 맞춤 레시피:**
  - **Ableton Live 12 Lite:** 내장 인스트루먼트(Drift/Simpler) 세팅 + 오디오 이펙트 랙(Audio Effect Rack) 체인 순서, 각 이펙트의 드라이브, 컷오프 주파수, 믹스 비율 등 구체적 수치
  - **Kurzweil PC3:** 추천 Program 번호/이름, VAST 오실레이터 알고리즘, KDFX 이펙트 번호, 슬라이더 1~9 및 모듈레이션 휠 할당값
  - **Guitar Rig 7 Player:** 인풋 게이트 → Skreamer (Drive/Tone) → Jump Amp (Gain/Master/Bass/Mid/Treble/Presence) → Matched Cabinet → Studio Reverb / Delay Man 세팅값

### 5.4 시각적 따라 만들기 UI (Visual Parameter Walkthrough)
- **이펙트 체인 플로우:** 신호 흐름(`Input -> Pre-FX -> Amp -> Cab -> Post-FX -> Output`)을 시각적 블록 다이어그램으로 표시
- **인터랙티브 파라미터 카드:**
  - 노브(Knob), 슬라이더(Slider), 토글(Switch) 컴포넌트로 현재 추천값 시각화
  - 파라미터 클릭 시 **[기능 설명 / 설정 목적 / 사운드 변화 / 튜닝 팁]** 팝업/확장 표시
  - "실제 소프트웨어 스크린샷"이 있는 경우 조작 위치 하이라이트 제공, 없는 경우 명확히 `[설명용 다이어그램]` 태그 부착
- **사운드 차이 피드백 보정 (Tuning Assistant):**
  - "소리가 너무 날카로워요", "저음이 뭉개져요", "공간감이 부족해요" 등 사용자의 피드백을 선택하거나 입력하면 파라미터 수정값(`Treble -15%`, `Drive -10`, `Low Cut +50Hz` 등)을 즉시 제시

### 5.5 개인 레퍼런스 라이브러리 (Library & Persistence)
- 검색 및 분석된 곡, 사운드 레시피를 로컬 SQLite에 원클릭 저장
- **사용자 커스텀 메모 및 값 오버라이드:** AI 추천 기본값과 사용자가 직접 귀로 듣고 수정한 최종 세팅값을 분리 저장하여 비교 가능
- 태그 검색, 장르별 분류, 장비별 필터링 기능 지원

### 5.6 엑셀(`.xlsx`) 정리 및 배치 내보내기 규격
- **스킬 활용:** 앞서 설치된 Anthropic의 `xlsx` 표준 스킬 가이드를 준수하여 생성
- **시트 구성:**
  1. `곡 개요 (Track Overview)`: 곡명, 아티스트, 발매연도, 장르, 템포, 키, 팩트 출처 링크
  2. `음악 분석 (Music Analysis)`: 화성, 리듬, 악기, 사운드, 프로덕션의 팩트/추정 구분표
  3. `사운드 레시피 (Sound Recipes)`: 대표 사운드별 장비 체인, 모듈명, 파라미터명, AI 추천값, 사용자 수정값, 튜닝 메모
- **포맷팅 규칙:** 통일된 컬러 헤더, 고정 너비 열 자동 맞춤, 가독성 높은 폰트, 상태 뱃지(FACT/INFERRED) 색상 강조 적용

---

## 6. 정보 수집 파이프라인 및 소스 전략

### 6.1 검색엔진 차단(CAPTCHA) 회피 전략
Google/Bing 등의 검색엔진은 자동화 요청 시 캡차 및 IP 차단이 발생합니다. 본 프로젝트는 검색엔진을 경유하지 않고 **목적 지향적 공공 데이터베이스 및 음악 전문 도메인 사이트에 직접 접근**하여 정보를 수집합니다:
1. **MusicBrainz Open API:** 곡명, 아티스트, 앨범, 발매일, 공식 퍼포머/참여 스태프 메타데이터 (JSON API 직수집, 캡차 없음)
2. **Wikipedia (MediaWiki API & HTML):** 곡의 녹음(Recording), 작곡(Composition), 사용 장비 및 프로덕션 관련 텍스트 추출 (캡차 없음)
3. **Sound On Sound (기사 아카이브):** 클래식 트랙 믹싱/레코딩 인사이드 스토리 직접 탐색
4. **Songsterr / Music Theory DB:** 공개된 악보/코드 진행 및 템포/키 정보 추출

### 6.2 브라우저 자동화 도구 환경 검증 결과
- **agent-browser CLI 점검 결과:**
  - npm 전역 설치(`agent-browser@0.43.0`) 및 스킬 파일 등록 완료.
  - 실행 시 시스템의 Windows Device Guard 보안 정책(`errno: -4094, blocked by your organization's Device Guard policy`)으로 인해 `agent-browser-win32-x64.exe` 바이너리 실행이 차단됨.
- **선정 및 대안:**
  - 본 PC에 이미 설치되어 있고 완벽히 실행 검증된 **Python Playwright (Chrome 채널)**를 브라우저 자동화 백엔드로 채택.
  - Playwright는 추가 외부 바이너리 차단 없이 시스템 Chrome을 직접 제어하여 JavaScript 렌더링 페이지 및 복잡한 DOM 요소 추출을 안정적으로 수행함을 확인.

---

## 7. 단계별 개발 로드맵 및 검증 기준 (Phased Roadmap)

> **대원칙:** 한 번에 한 단계씩 진행하며, 각 단계의 완료 조건을 검증하고 사용자의 승인을 득한 후 다음 단계로 착수합니다.

| 단계 | 주요 작업 내용 | 핵심 결과물 | 완료 및 검증 기준 |
| :---: | :--- | :--- | :--- |
| **0단계**<br>*(현재)* | **개발 기획서 및 실행 환경 점검**<br>- 프로젝트 폴더/Git 세팅<br>- Python, Node, 브라우저 자동화 환경 검증<br>- 전체 기획서 작성 (`docs/PROJECT_PLAN.md`) | `docs/PROJECT_PLAN.md`<br>`worklogs/2026-11-13/`<br>환경 검증 보고 | 사용자가 개발 기획서와 기술 스택, 환경 점검 결과를 검토하고 승인 완료 |
| **1단계** | **AI 음악 분석 엔진 개발**<br>- 곡명/아티스트 입력 처리 CLI/스크립트<br>- Playwright 기반 신뢰 사이트 직수집 모듈<br>- LLM 분석 프롬프트 및 사실/추정 분리 엔진<br>- 다장르 샘플 곡 검증 | `app/core/collector.py`<br>`app/core/analyzer.py`<br>분석 결과 샘플 | 실제 곡(3곡 이상) 대상 분석 결과에서 사실과 추정, 출처가 명확히 분리 출력됨을 확인 |
| **2단계** | **사운드 구현 도우미 엔진 개발**<br>- 첫 실험 대상: **퍼즈 기타(Fuzz Guitar)**<br>- Ableton 12 Lite, PC3, Guitar Rig 7 Player 무료 버전 매핑 규칙 구현<br>- 체인 및 구체적 파라미터 값 생성<br>- 사용자 피드백 기반 튜닝 알고리즘 | `app/core/gear_mapper.py`<br>`docs/GEAR_SPECS.md`<br>퍼즈 기타 레시피 샘플 | 사용자가 보유 장비(GR7 Player/Live Lite 등)에서 실제로 노브를 조작하여 소리를 만들 수 있는 구체적 수치 검증 |
| **3단계** | **시각적 따라 만들기 UI 개발**<br>- HTML5/Tailwind 기반 노브 및 슬라이더 컴포넌트<br>- 이펙트 체인 신호 흐름 시각화<br>- 파라미터별 설명 팝업 및 튜닝 피드백 모달<br>- 실제 UI와 설명용 다이어그램 구분 표기 | `app/static/js/knob.js`<br>`app/static/js/chain.js`<br>인터랙티브 가이드 페이지 | 긴 텍스트 없이 화면의 노브/슬라이더만 보고도 순서대로 조작 가능한 UI 완성 |
| **4단계** | **음악 분석 및 검색 UI 통합**<br>- 곡 검색창 및 실시간 수집/분석 로딩 UI<br>- 5대 음악 분석 차원 뷰어<br>- 대표 사운드 선택 시 사운드 구현 도우미로 즉시 전환 연동 | `app/static/index.html`<br>`app/api/search.py`<br>`app/api/recipe.py` | 곡 검색 → 음악 분석 확인 → 대표 사운드 선택 → 구현 가이드 확인이 하나의 끊김 없는 흐름으로 동작 |
| **5단계** | **사용자 편집, 저장 및 엑셀 내보내기**<br>- SQLite DB 연동 및 레퍼런스 저장/조회/수정<br>- 사용자 오버라이드 값 및 메모 저장<br>- `xlsx` 표준 스킬 기반 정형 엑셀 다운로드 | `app/db/models.py`<br>`app/core/excel_exporter.py`<br>`app/api/export.py` | 웹앱 재실행 후에도 저장된 레시피 조회 가능 및 엑셀 다운로드 파일 정상 열람 확인 |
| **6단계** | **통합 테스트 및 시제품 패키징**<br>- 전체 시나리오 E2E 테스트 및 예외 처리<br>- 원클릭 실행 스크립트(`run.bat`) 제공<br>- 최종 사용자 매뉴얼(`README.md`) 작성 | `run.bat`<br>`README.md`<br>최종 검증 보고서 | 터미널 조작 없이 로컬 웹 브라우저에서 안정적으로 구동되는 MVP 완성 |

---

## 8. 주요 기술적 위험(Risks) 및 대응 방안

| 위험 요인 | 영향도 | 대응 방안 |
| :--- | :---: | :--- |
| **1. 외부 웹사이트 차단 / 봇 감지** | 높음 | 검색엔진을 경유하지 않고 MusicBrainz API, Wikipedia 등 공개 API/정적 엔드포인트를 우선 활용하며, 헤더 위장 및 타임아웃/폴백 로직 구현. |
| **2. AI 환각(Hallucination)에 의한 잘못된 장비 기능 추천** | 높음 | `docs/GEAR_SPECS.md`에 지원 장비의 엄격한 기능 화이트리스트(허용된 이펙트/파라미터 목록)를 정의하고, LLM 출력 결과를 정규화 검증기로 필터링하여 없는 기능은 절대 노출되지 않도록 차단. |
| **3. Windows 보안 정책(Device Guard) 충돌** | 보통 | 검증되지 않은 외부 실행파일 배포를 지양하고, 시스템 기본 Chrome과 Python 표준 라이브러리 및 기검증된 Playwright 채널만 사용하여 충돌을 원천 차단. |
| **4. 사용자의 서로 다른 LLM API 키 포맷** | 낮음 | OpenAI, Google Gemini, Anthropic API 키를 모두 수용할 수 있는 통합 LLM Client 인터페이스를 구현하고, 키 미입력 시에도 크롤링 기반 팩트 데이터는 정상 출력되도록 설계. |

---

## 9. 0단계 완료 검증 체크리스트

- [x] 작업 디렉터리(`C:\Antigravity\261113`) 확인 및 Git 저장소 초기화 (`main` 브랜치)
- [x] `.gitignore` 파일 설정
- [x] `worklogs/2026-11-13/worklog.md` 작업 일지 폴더 및 파일 생성
- [x] Python 3.14, Node v24, Git 실행 환경 점검 완료
- [x] `agent-browser` 스킬 설치 확인 및 Device Guard 보안 정책 영향 분석
- [x] 대체 브라우저 자동화(Python Playwright + Chrome) 가용성 및 신뢰 사이트 데이터 직수집 테스트 성공
- [x] 전체 시스템 설계, 폴더 구조, 데이터 파이프라인, 단계별 로드맵 기획서(`docs/PROJECT_PLAN.md`) 작성 완료
- [ ] **사용자 검토 및 1단계 착수 승인 (대기 중)**
