# 📋 SoundCraft 프로젝트 인수인계 문서 (PROJECT_HANDOFF.md)

> **최종 갱신일:** 2026-11-13  
> **프로젝트 루트:** `C:\Antigravity\261113`  
> **현재 진행 상태:** **4단계 완료 ➔ 5단계 착수 대기**  
> **재작업 요청 프롬프트:** `“PROJECT_HANDOFF.md 읽고 이어서 진행해줘”`

---

## 1. 프로젝트 핵심 정보 및 작업 원칙

- **프로젝트명:** SoundCraft MVP
- **목표:** 음악의 특징을 5대 차원으로 분석하고, 사용자가 실제 보유한 기본 장비(Live 12 Lite, PC3, Guitar Rig 7 Player 무료 버전)로 원하는 사운드를 직접 구현할 수 있도록 돕는 로컬 웹앱 개발.
- **핵심 원칙:**
  1. **한 번에 한 단계씩 진행**하고 단계별 검증 및 사용자 승인 후 다음 단계 착수.
  2. 작업할 때마다 **당일 날짜 폴더(`worklogs/YYYY-MM-DD/`)**에 작업 일지 및 테스트 결과 저장.
  3. 소스코드는 날짜별로 복제하지 않고 **`app/` 정규 디렉터리**에서 단일 관리.
  4. **신뢰성 우선:** 검증된 사실(`[FACT]`), AI 추정(`[INFERRED]`), 미확인(`[UNVERIFIED]`) 엄격 구분 및 출처 명시.
  5. **화이트리스트 준수:** 없는 장비 기능이나 유료 플러그인을 임의로 날조하지 않음 ([docs/GEAR_SPECS.md](file:///C:/Antigravity/261113/docs/GEAR_SPECS.md)).

---

## 2. 현재까지 완료된 작업 (0단계 ~ 4단계)

### ✅ 0단계: 개발 기획서 및 환경 점검
- Git 저장소 초기화 (`main` 브랜치) 및 `.gitignore` 설정 완료
- Python 3.14.7, Node v24.21.0, Playwright 1.64.0 런타임 점검 완료
- `agent-browser` 스킬 설치 확인 및 Windows Device Guard 차단 한계 파악 ➔ 시스템 승인된 **Python Playwright (Chrome 채널)**를 데이터 수집 및 UI 테스트 표준으로 확정
- 전체 시스템 개발 기획서 작성: [docs/PROJECT_PLAN.md](file:///C:/Antigravity/261113/docs/PROJECT_PLAN.md)

### ✅ 1단계: AI 음악 분석 엔진 실험
- 봇 차단 없는 비검색엔진 직수집 파이프라인 개발: [app/core/collector.py](file:///C:/Antigravity/261113/app/core/collector.py) (MusicBrainz REST API + Wikipedia API)
- 5대 음악 분석 차원(화성, 리듬, 악기, 사운드 질감, 프로덕션) Pydantic 모델 구축: [app/core/models.py](file:///C:/Antigravity/261113/app/core/models.py)
- 멀티 LLM(Gemini, OpenAI, Claude) 및 오프라인 정밀 분석 엔진 개발: [app/core/analyzer.py](file:///C:/Antigravity/261113/app/core/analyzer.py)
- CLI 인터페이스([main_cli.py](file:///C:/Antigravity/261113/main_cli.py)) 및 3개 장르(Grunge, Synthpop, Funk) 테스트 검증 완료: [worklogs/2026-11-13/test_results_phase1.md](file:///C:/Antigravity/261113/worklogs/2026-11-13/test_results_phase1.md)

### ✅ 2단계: 사운드 구현 도우미 실험 (퍼즈 기타)
- 3대 지원 장비 허용 기능 화이트리스트 명세서 작성: [docs/GEAR_SPECS.md](file:///C:/Antigravity/261113/docs/GEAR_SPECS.md)
  - Guitar Rig 7 Player (무료): Skreamer + Jump(JCM800) + Matched Cab 4x12
  - Ableton Live 12 Lite: Saturator(Sinoid Fold) + Auto Filter(5.2kHz LP)
  - Kurzweil PC3: Program #169 + KDFX Parametric Overdrive + 슬라이더 1~4번
- 장비별 레시피 및 지능형 피드백 튜닝 엔진 개발: [app/core/gear_mapper.py](file:///C:/Antigravity/261113/app/core/gear_mapper.py)
- 단위 테스트 5종 100% 통과: [worklogs/2026-11-13/test_results_phase2.md](file:///C:/Antigravity/261113/worklogs/2026-11-13/test_results_phase2.md)

### ✅ 3단계: 시각적인 따라 만들기 UI
- FastAPI 웹 서버 및 REST API 구축: [app/main.py](file:///C:/Antigravity/261113/app/main.py), [app/api/recipe.py](file:///C:/Antigravity/261113/app/api/recipe.py)
- 스튜디오 랙 디자인 프런트엔드 개발: [app/static/index.html](file:///C:/Antigravity/261113/app/static/index.html), [app/static/css/style.css](file:///C:/Antigravity/261113/app/static/css/style.css)
- 270도 회전 SVG 오디오 노브 컴포넌트 개발: [app/static/js/knob.js](file:///C:/Antigravity/261113/app/static/js/knob.js)
- 파라미터 인스펙터 및 원클릭 피드백 튜닝 로직 연동: [app/static/js/app.js](file:///C:/Antigravity/261113/app/static/js/app.js)
- Playwright E2E 브라우저 테스트 및 스크린샷 검증 완료: [worklogs/2026-11-13/test_results_phase3.md](file:///C:/Antigravity/261113/worklogs/2026-11-13/test_results_phase3.md)

### ✅ 4단계: 음악 분석 및 검색 UI 통합
- 곡 검색 REST API 엔드포인트 구현: [app/api/search.py](file:///C:/Antigravity/261113/app/api/search.py)
- 단일 페이지 내 검색창, 트랙 팩트 개요, 5대 다차원 분석 카드 그리드 렌더링
- 대표 사운드 카드에서 `[🎛️ 내 장비로 사운드 구현하기]` 클릭 시 노브 조작 랙으로 부드럽게 스크롤 연결
- 검색부터 사운드 구현까지 전체 흐름 Playwright E2E 통합 테스트 통과 및 풀페이지 스크린샷 캡처: [worklogs/2026-11-13/test_results_phase4.md](file:///C:/Antigravity/261113/worklogs/2026-11-13/test_results_phase4.md)

---

## 3. 핵심 파일 및 디렉터리 맵

| 분류 | 파일 경로 | 설명 |
| :--- | :--- | :--- |
| **기획/명세** | [docs/PROJECT_PLAN.md](file:///C:/Antigravity/261113/docs/PROJECT_PLAN.md) | 전체 개발 기획서 (아키텍처, 6단계 로드맵) |
| | [docs/GEAR_SPECS.md](file:///C:/Antigravity/261113/docs/GEAR_SPECS.md) | 3대 장비 허용 기능 화이트리스트 |
| **백엔드 소스** | [app/main.py](file:///C:/Antigravity/261113/app/main.py) | FastAPI 애플리케이션 엔트리포인트 |
| | [app/api/search.py](file:///C:/Antigravity/261113/app/api/search.py) | 곡 검색 & 5대 분석 API |
| | [app/api/recipe.py](file:///C:/Antigravity/261113/app/api/recipe.py) | 사운드 레시피 및 실시간 튜닝 API |
| | [app/core/collector.py](file:///C:/Antigravity/261113/app/core/collector.py) | MusicBrainz & Wikipedia 팩트 직수집기 |
| | [app/core/analyzer.py](file:///C:/Antigravity/261113/app/core/analyzer.py) | 5대 차원 분석 엔진 |
| | [app/core/gear_mapper.py](file:///C:/Antigravity/261113/app/core/gear_mapper.py) | 장비별 레시피 및 피드백 튜닝 엔진 |
| | [app/core/models.py](file:///C:/Antigravity/261113/app/core/models.py) | Pydantic 데이터 모델 |
| **프런트엔드** | [app/static/index.html](file:///C:/Antigravity/261113/app/static/index.html) | 통합 웹앱 단일 페이지 (SPA) |
| | [app/static/css/style.css](file:///C:/Antigravity/261113/app/static/css/style.css) | 스튜디오 랙 테마 스타일시트 |
| | [app/static/js/knob.js](file:///C:/Antigravity/261113/app/static/js/knob.js) | 인터랙티브 오디오 노브 컴포넌트 |
| | [app/static/js/app.js](file:///C:/Antigravity/261113/app/static/js/app.js) | 검색, 화면 전환 및 조작 스크립트 |
| **실행 스크립트**| [run_app.py](file:///C:/Antigravity/261113/run_app.py) | 웹앱 로컬 구동 (`http://127.0.0.1:8000`) |
| | [main_cli.py](file:///C:/Antigravity/261113/main_cli.py) | CLI 터미널 실행 인터페이스 |
| **테스트 스크립트**| [tests/test_analyzer.py](file:///C:/Antigravity/261113/tests/test_analyzer.py) | 음악 분석 엔진 단위 테스트 |
| | [tests/test_gear_mapper.py](file:///C:/Antigravity/261113/tests/test_gear_mapper.py) | 장비 매퍼 단위 테스트 |
| | [tests/test_ui.py](file:///C:/Antigravity/261113/tests/test_ui.py) | UI E2E 테스트 (Playwright) |
| | [tests/test_integration.py](file:///C:/Antigravity/261113/tests/test_integration.py) | 전체 통합 E2E 테스트 |
| **작업 일지/결과**| [worklogs/2026-11-13/worklog.md](file:///C:/Antigravity/261113/worklogs/2026-11-13/worklog.md) | 당일 누적 작업 일지 |
| | [worklogs/2026-11-13/test_results_phase4.md](file:///C:/Antigravity/261113/worklogs/2026-11-13/test_results_phase4.md) | 4단계 최종 테스트 결과 리포트 |
| **설정/환경** | [README.md](file:///C:/Antigravity/261113/README.md) | 프로젝트 상세 안내서 |
| | [.env.example](file:///C:/Antigravity/261113/.env.example) | AI API 키 환경변수 템플릿 |
| | [.gitignore](file:///C:/Antigravity/261113/.gitignore) | Git 제외 설정 (Python, .env, DB, 임시파일) |

---

## 4. 앞으로 해야 할 작업 (5단계 & 6단계 로드맵)

### 📌 5단계: 사용자 편집, 저장 및 엑셀 내보내기 (다음 단계)
1. **SQLite3 데이터베이스 구축**:
   - `app/db/database.py`: 로컬 단일 DB 파일(`data/soundcraft.db`) 연결 세션
   - `app/db/models.py`: 분석된 트랙, 5대 분석 데이터, 사운드 레시피, 사용자 오버라이드 값, 개인 메모 테이블 스키마 정의
2. **저장/조회 REST API 개발**:
   - `app/api/library.py`: 분석 결과 저장(`POST /api/library/save`), 저장 목록 조회(`GET /api/library`), 상세 조회/삭제
3. **사용자 편집 보관 기능**:
   - AI 추천 기본값과 사용자가 직접 수정한 파라미터(노브 값)를 분리 저장하여 비교 가능
   - 곡별/사운드별 개인 메모(예: "우리 밴드 합주용 세팅", "기타 픽업 프론트 추천") 저장
4. **정규 엑셀(`.xlsx`) 내보내기 기능 구현**:
   - Anthropic 공식 `xlsx` 스킬 표준을 준수하여 `openpyxl` 기반 생성기(`app/core/excel_exporter.py`) 구현
   - 시트 1: `곡 개요 (Track Overview)`
   - 시트 2: `5대 음악 분석 (Music Analysis)`
   - 시트 3: `사운드 레시피 (Sound Recipes)` - 장비별 체인, 노브 파라미터, AI 추천값 vs 사용자 수정값, 튜닝 팁
   - 웹 UI에 `[📥 엑셀 내보내기 (.xlsx)]` 다운로드 버튼 탑재
5. **검증 및 보고**:
   - 웹앱 재시작 후에도 저장된 결과가 온전히 보존되는지 검증
   - 생성된 엑셀 파일의 서식, 시트, 수식 유효성 검증

### 📌 6단계: 통합 테스트 및 시제품 완성
1. 전체 사용자 시나리오 E2E 최종 검증
2. 오류 처리(네트워크 단절, 특수문자 곡명, 존재하지 않는 곡 등) 및 예외 복구 점검
3. Windows 환경 원클릭 실행 배치 파일(`run.bat`) 생성
4. 최종 사용자 매뉴얼 및 시제품 패키징 완료

---

## 5. 재작업 시 실행 지시 (Agent Instructions)

새로운 대화나 세션에서 사용자가 **`“PROJECT_HANDOFF.md 읽고 이어서 진행해줘”`**라고 요청하면:

1. 본 문서([PROJECT_HANDOFF.md](file:///C:/Antigravity/261113/PROJECT_HANDOFF.md))를 읽고 현재 상태가 **4단계 완료 상태**임을 인지합니다.
2. 당일 날짜로 새 폴더(`worklogs/YYYY-MM-DD/`)가 필요한지 확인하고 일지를 준비합니다.
3. 곧바로 **5단계(사용자 편집, 저장 및 엑셀 내보내기 기능 개발)**를 시작합니다:
   - SQLite DB 세션 및 모델 구축
   - 저장/조회 API 구현
   - `xlsx` 스킬 가이드 준수 엑셀 생성기 개발
   - UI에 라이브러리 모달 및 엑셀 다운로드 버튼 연결
   - 검증 테스트 수행 및 일지/테스트 결과서 작성 후 보고
