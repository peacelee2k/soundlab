# SoundCraft MVP 개발 요약

> 작성일: 2026-12-17
> 프로젝트 루트: `C:\Antigravity\261113`
> 현재 상태: **5·6단계 구현 및 검증 완료, 사용자 승인 대기. 패키징 미수행, README 미작성. 다음 작업: 1차 수정(UI/기능) 지시 대기**
> 최종 갱신: 2026-12-17

---

## 1. 프로젝트 개요

- **목적:** 음악의 특징을 5대 차원(화성, 리듬, 악기, 사운드 질감, 프로덕션)으로 분석하고, 사용자가 보유한 기본 장비로 원하는 사운드를 구현하도록 돕는 로컬 웹앱
- **대상 장비 (화이트리스트, `docs/GEAR_SPECS.md` 기준)**
  - Native Instruments Guitar Rig 7 Player (무료 버전)
  - Ableton Live 12 Lite
  - Kurzweil PC3 (하드웨어)
- **핵심 원칙**
  - 단계별 진행 후 사용자 승인
  - 검증된 사실 `[FACT]`, AI 추정 `[INFERRED]`, 미확인 `[UNVERIFIED]` 구분 및 출처 명시
  - 없는 장비 기능이나 유료 플러그인을 임의로 만들지 않음
  - 소스는 `app/`에서 단일 관리, 일지는 날짜 폴더 `worklogs/YYYY-MM-DD/`에 저장

---

## 2. 단계별 진행 현황

| 단계 | 내용 | 상태 |
| :--- | :--- | :--- |
| 0 | 기획, 환경 점검, Git 초기화 | 완료 |
| 1 | AI 음악 분석 엔진 (수집기, 모델, 분석기, CLI) | 완료 |
| 2 | 퍼즈 기타 사운드 레시피 및 피드백 튜닝 | 완료 |
| 3 | 스튜디오 랙 UI, 노브, 인스펙터 | 완료 |
| 4 | 곡 검색 및 5대 분석 UI 통합 | 완료 |
| 5 | 사용자 편집, SQLite 저장, 라이브러리, 엑셀 내보내기 | 구현 완료 (잔여 작업 3건 모두 반영, 사용자 승인 대기) |
| 6 | 통합 테스트, 오류 처리, `run.bat`, 매뉴얼, 패키징 | 구현 및 검증 완료 (사용자 승인 대기). 패키징(exe) 미수행, `README.md` 미작성 |
| 수정 1차 | UI 및 기능 수정 (패키징 전) | **대기 중**: 기획 에이전트가 이 문서를 읽고 수정 지시사항 작성 예정 |

> 기획서(`docs/PROJECT_PLAN.md`) 기준 6단계가 마지막 단계이며 7단계는 정의되어 있지 않음. 패키징 전 UI/기능 수정은 6단계 승인 이후 별도 수정 단계로 진행.

---

## 3. 기술 스택

- **백엔드:** Python 3.14, FastAPI, Pydantic, Uvicorn
- **DB:** SQLite3 (표준 라이브러리), 기본 경로 `data/soundcraft.db` (환경변수 `SOUNDCRAFT_DB_PATH`로 변경 가능)
- **엑셀:** openpyxl
- **외부 데이터:** MusicBrainz REST API, Wikipedia API (봇 차단 없는 직접 조회 방식)
- **AI 분석:** Gemini, OpenAI, Anthropic 멀티 프로바이더 및 오프라인 분석 엔진 (`.env`에서 키 설정)
- **프런트엔드:** 단일 페이지 HTML, 바닐라 JS, SVG 노브 컴포넌트
- **테스트:** unittest, Playwright (Chrome 채널)

---

## 4. 디렉터리 구조

```
C:\Antigravity\261113
├── app/
│   ├── main.py              FastAPI 진입점, 라우터 등록, 시작 시 init_db()
│   ├── config.py            설정, .env 로드, DATA_DIR
│   ├── api/
│   │   ├── search.py        POST /api/search        곡 검색 및 5대 분석
│   │   ├── recipe.py        GET /api/recipe/fuzz    레시피 조회
│   │   │                    POST /api/recipe/tune   원클릭 피드백 튜닝
│   │   └── library.py       /api/library/*          저장, 목록, 상세, 수정, 삭제, 엑셀
│   ├── core/
│   │   ├── collector.py     MusicBrainz, Wikipedia 팩트 수집
│   │   ├── analyzer.py      5대 차원 분석 엔진 (멀티 LLM, 오프라인)
│   │   ├── gear_mapper.py   장비별 레시피, 피드백 튜닝
│   │   ├── models.py        Pydantic 모델
│   │   └── excel_exporter.py 3시트 xlsx 생성
│   ├── db/
│   │   ├── database.py      연결, init_db()
│   │   ├── models.py        스키마 (tracks, saved_recipes, param_overrides)
│   │   └── repository.py    CRUD, 수정값 검증
│   └── static/
│       ├── index.html       단일 페이지 UI
│       ├── css/style.css    스튜디오 랙 테마
│       └── js/
│           ├── app.js       검색, 레시피 렌더링, 수정값, 저장, 라이브러리
│           └── knob.js      SVG 노브 컴포넌트
├── tests/
│   ├── test_analyzer.py        분석 엔진 단위 테스트
│   ├── test_gear_mapper.py     장비 매퍼 단위 테스트
│   ├── test_library.py         라이브러리 단위 테스트 (19개)
│   ├── test_error_handling.py  오류 처리 단위 테스트 (10개, 6단계 신규)
│   ├── test_ui.py              UI E2E (포트 8000)
│   ├── test_integration.py     검색→레시피 통합 E2E (포트 8001)
│   └── test_library_ui.py      저장/목록/엑셀 E2E (포트 8002)
├── docs/
│   ├── PROJECT_PLAN.md         전체 기획서
│   ├── GEAR_SPECS.md           장비 기능 화이트리스트
│   ├── USER_MANUAL.md          사용자 매뉴얼 (6단계 신규)
│   └── DEVELOPMENT_SUMMARY.md  이 문서
├── worklogs/2026-12-17/       작업 일지 및 단계별 테스트 결과 (통합 폴더)
├── data/                      SQLite DB 저장 위치 (git 제외)
├── main_cli.py                CLI 실행기
├── run_app.py                 웹앱 실행 (http://127.0.0.1:8000, reload 모드)
├── run.bat                    원클릭 실행 (Python 확인, 패키지 자동 설치, 브라우저 열기) (6단계 신규)
├── requirements.txt           실행 의존성 (6단계 신규)
├── requirements-dev.txt       테스트 의존성, httpx2 포함 (6단계 신규)
├── PROJECT_HANDOFF.md         인수인계 문서
├── README.md                  미작성 (패키징 단계와 함께 작성 예정)
├── .env.example
└── .gitignore
```

---

## 5. 단계별 상세

### 0단계: 기획 및 환경
- Git 저장소 초기화 (`main` 브랜치), `.gitignore` 설정
- 런타임 점검: Python 3.14.7, Node v24.21.0, Playwright 1.64.0
- Windows Device Guard 제약으로 `agent-browser` 대신 Python Playwright (Chrome 채널) 채택
- 기획서 작성: `docs/PROJECT_PLAN.md`

### 1단계: 음악 분석 엔진
- `collector.py`: MusicBrainz 녹음 정보와 Wikipedia 인포박스(Producer, Studio, Recorded, Released, Genre, Writer, Label) 파싱
- `models.py`: 5대 차원 Pydantic 모델. 각 항목은 status(FACT/INFERRED/UNVERIFIED), content, details, source, confidence 보유
- `analyzer.py`: 수집 팩트를 바탕으로 LLM 분석. API 키가 없으면 오프라인 분석 사용
- 테스트 및 결과: `worklogs/2026-12-17/test_results_phase1.md`

### 2단계: 사운드 레시피 (퍼즈 기타)
- `gear_mapper.py`: 장비별 신호 체인과 파라미터 정의
  - Guitar Rig 7: Noise Gate, Skreamer, Jump(JCM800), Matched Cabinet 4x12, Studio Reverb
  - Ableton Live 12 Lite: Saturator, Auto Filter, EQ Eight 등
  - Kurzweil PC3: KDFX Distortion, Physical Sliders 등
- `apply_feedback_tuning()`: 피드백 4종 (`too_harsh`, `too_muddy`, `lacks_sustain`, `too_dry`)에 따라 값을 조정하고 조정 사유 반환
- 테스트: `tests/test_gear_mapper.py` 통과

### 3단계: 시각적 UI
- FastAPI 서버, 스튜디오 랙 디자인
- 270도 회전 SVG 노브 (`knob.js`): 단위(0~10, 0~127, %, dB, Hz, kHz, s, ms)별 정규화
- 노브 클릭 시 인스펙터에 파라미터 이름, 설정값, 목적, 튜닝 팁 표시
- E2E 테스트: `tests/test_ui.py`

### 4단계: 검색 UI 통합
- `POST /api/search`: 곡명과 아티스트 입력 → 수집 → 분석 → 결과 반환
- 화면 흐름: 검색 → 팩트 카드 → 5대 분석 카드 → 대표 사운드 목록 → `[내 장비로 사운드 구현하기]` 클릭 시 노브 랙으로 스크롤
- E2E 테스트: `tests/test_integration.py` (외부 API 필요)

### 5단계: 사용자 편집, 저장, 엑셀 내보내기

**DB 스키마 (`app/db/models.py`)**
- `tracks`: 곡 (제목, 아티스트, 발매연도, 장르, 분석 JSON, 곡 메모). 제목+아티스트(대소문자 무시)로 중복 판정
- `saved_recipes`: 곡에 저장된 사운드 (장비, 사운드명, AI 기본 레시피 JSON, 사운드 메모). 한 곡에 여러 개 가능
- `param_overrides`: 사용자 수정값 (AI 추천값과 사용자 값을 함께 저장). `(recipe_id, module_order, param_name)` 유일

**API (`app/api/library.py`, prefix `/api/library`)**

| 메서드 | 경로 | 설명 |
| :--- | :--- | :--- |
| POST | `/save` | 분석 결과 + 레시피 + 수정값 저장 |
| GET | `` | 곡 목록 (사운드 개수 포함) |
| GET | `/{track_id}` | 곡 상세 (분석, 사운드, 수정값) |
| GET | `/export.xlsx` | 전체 또는 `?track_id=` 지정 엑셀 |
| PUT | `/{track_id}/memo` | 곡 메모 수정 |
| PUT | `/recipes/{recipe_id}` | 사운드 메모 및 수정값 전체 교체 |
| DELETE | `/recipes/{recipe_id}` | 사운드 삭제 |
| DELETE | `/{track_id}` | 곡 삭제 (사운드, 수정값 CASCADE) |

**수정값 검증 규칙 (`repository.py`)**
- 레시피에 없는 모듈이나 파라미터는 거부 (400)
- 빈 값은 거부 (400)
- AI 추천값과 같은 값은 수정으로 기록하지 않음
- 같은 키가 중복되면 첫 번째만 사용
- 검증 실패 시 전체 저장 롤백
- AI 추천값(`ai_value`)은 클라이언트 입력이 아니라 서버의 `GearMapper`로 재생성한 기본값

**엑셀 (`app/core/excel_exporter.py`, openpyxl)**
1. `곡 개요 (Track Overview)`: 곡명, 아티스트, 발매연도, 장르, 사운드 수, 메모, 저장/수정 시각
2. `5대 음악 분석 (Music Analysis)`: 곡별 15개 항목 (5차원 x 3항목), 검증 상태, 내용, 출처, 신뢰도
3. `사운드 레시피 (Sound Recipes)`: 장비 체인별 파라미터, AI 추천값, 사용자 수정값, 수정 여부, 설정 목적, 튜닝 팁. 수정된 행은 노란색 강조
- `= + - @`로 시작하는 텍스트는 수식으로 해석되지 않도록 문자열 타입으로 저장

**프런트엔드 (`index.html`, `app.js`)**
- 인스펙터 "내 설정값" 입력, `적용`, `AI값 복원` 버튼
- 저장 바: 사운드 메모, `라이브러리에 저장`, `저장 목록 열기`, `엑셀 내보내기`
- 라이브러리 모달: 곡 목록, 곡 상세, 곡 메모 저장, 사운드 메모 저장, 사운드 삭제, 곡 삭제, 곡별 엑셀

**검증 결과**
- 단위 테스트 `tests/test_library.py`: 19/19 통과
- API 실서버 검증: 저장, 수정, 삭제, 404, 400, 엑셀 다운로드 정상
- 재시작 후 보존 확인: 메모, 레시피 메모, 수정값 유지
- E2E `tests/test_library_ui.py`: 1/1 통과
- 상세 결과: `worklogs/2026-12-17/test_results_phase5.md`

**5단계에서 발견 및 수정한 문제**
- `init_db()`가 `with sqlite3.connect()`로 커넥션을 닫지 않아 Windows에서 DB 파일 잠금 발생 → `try/finally`로 명시적 close
- 수식 주입 테스트 초기 버전이 항상 통과하는 무효 테스트였음 → 악성 문자열을 실제로 넣고 셀 타입을 검사하도록 재작성

**5단계 잔여 작업 (구현 완료, 사용자 승인 대기)**

사용자 결정 사항 (2026-12-17 확정) 및 구현 상태:

| 항목 | 결정 | 구현 상태 |
| :--- | :--- | :--- |
| 원클릭 피드백으로 바뀐 값 | 기본 저장에서는 제외. 사용자가 원하면 **별도 저장 버튼**으로 포함 저장 | 완료 (`🎧 피드백 값 포함 저장`, `saveToLibrary(true)`) |
| 노브 회전 각도 | 수정값에 맞게 적절히 갱신 (구현 방식은 개발자 판단) | 완료 (`refreshParamDisplay`, `effectiveValue`, `knob.js` arc 플래그 수정) |
| 장비 탭 전환 시 수정값 | **기본은 기존 설정 유지**. 저장 시 기존 사운드가 있으면 덮어쓰기 또는 새로 저장 선택 | 완료 (`gearState` 장비별 보관, 중복 시 confirm 분기, `overwrite_recipe_id`) |

추가 API: `GET /api/library/check-duplicate` (같은 곡·장비·사운드 존재 여부 확인)

5단계 추가 검증 (2026-12-17):
- 브라우저 노브 검증 9/9 통과 (수정값 적용 시 회전각 갱신, AI값 복원 시 원위치)
- 브라우저 저장 검증 19/19 통과 (기본/포함 저장 구분, 덮어쓰기/새 항목, 장비 탭 상태 유지)
- 단위/회귀 `test_library`, `test_library_ui`, `test_gear_mapper`, `test_analyzer` 28/28 통과
- 검증 스크립트는 저장소 밖 임시 경로에서 임시 DB(`SOUNDCRAFT_DB_PATH`)를 사용하여 실제 사용자 DB에 영향 없음

---

## 6. 테스트 현황

| 파일 | 대상 | 상태 |
| :--- | :--- | :--- |
| `tests/test_analyzer.py` | 분석 엔진 | 통과 (2026-12-17 재실행) |
| `tests/test_gear_mapper.py` | 장비 매퍼 | 통과 (2026-12-17 재실행) |
| `tests/test_library.py` | 라이브러리 CRUD, 검증, 엑셀 | 19/19 통과 |
| `tests/test_library_ui.py` | 저장 → 목록 → 메모 → 엑셀 E2E | 1/1 통과 |
| `tests/test_ui.py` | 기본 UI E2E | 통과 (6단계에서 실패 원인 수정: 랙을 실제 흐름으로 열도록 변경) |
| `tests/test_error_handling.py` | 네트워크 단절, 없는 곡, 특수문자, 빈 입력 | 10/10 통과 (6단계 신규) |
| `tests/test_integration.py` | 검색 → 레시피 E2E (외부 API) | 6단계 E2E에서 동일 흐름을 실제 외부 API로 확인. 단독 파일은 재실행 필요 |

자동 테스트 합계: **39/39 통과** (2026-12-17, analyzer, gear_mapper, library, library_ui, ui, error_handling)

브라우저 E2E (6단계, 임시 DB, 외부 API 실제 호출): **13/13 통과** (`worklogs/2026-12-17/test_results_phase6.md`)

`run.bat` 실행: 서버 기동, `GET /` 200, `POST /api/search` 200 확인 (`echo. | run.bat`으로 확인)

실행 명령:
```
python -m unittest tests.test_library
python -m unittest tests.test_library_ui
python -m unittest tests.test_ui
python -m unittest tests.test_error_handling
python -m unittest tests.test_integration
```

테스트 의존성 설치: `python -m pip install -r requirements-dev.txt`

---

## 7. 알려진 제약 및 주의점

1. 검색과 분석은 MusicBrainz, Wikipedia 외부 API에 의존. 네트워크가 없거나 API가 응답하지 않으면 분석이 실패하거나 팩트가 비어 있음
2. 외부 API 응답에 따라 검색 결과가 달라질 수 있어 E2E 테스트가 간헐적으로 실패할 수 있음
3. 장비 탭 상태(수정값, 피드백 결과)는 브라우저 메모리에만 있으므로 새로고침 시 초기화됨 (저장된 데이터만 영구 보관)
4. 페이지 로드 시 사운드 랙은 자동으로 열리지 않음 (CSS 기본 숨김, 분석 후 대표 사운드 버튼으로 열림). 테스트도 이 흐름을 따름
5. Anthropic `xlsx` 스킬이 환경에 없어 openpyxl 표준 서식으로 대체
6. Windows 환경에서 DB 파일을 열어둔 상태로 삭제하면 잠금 오류가 발생할 수 있음
7. 네트워크 단절 및 "곡 없음" 안내는 모킹 테스트로만 검증됨. 실제 인터넷 차단 상태에서는 미확인
8. `run.bat`의 패키지 자동 설치 분기는 패키지가 이미 설치된 환경에서만 확인됨 (미설치 환경 미확인)
9. 콘솔 인코딩: `run.bat`은 `chcp 65001`과 `PYTHONUTF8=1` 사용. `run_app.py`에서 이모지 출력 금지 (cp949 오류 이력)
10. 배치 파일(`run.bat`)은 CRLF 줄바꿈으로 저장해야 함 (LF 저장 시 `if errorlevel` 구문 오류)

---

## 8. 6단계 현황 및 남은 항목

완료 (구현 및 검증):
1. 전체 사용자 시나리오 E2E 검증 (13/13)
2. 오류 처리: 네트워크 단절(503), 없는 곡(404), 특수문자, 빈 입력(400)
3. `run.bat` 작성 및 서버 기동 확인
4. 사용자 매뉴얼 `docs/USER_MANUAL.md`
5. 일지 `worklogs/2026-12-17/test_results_phase6.md` 작성

남은 항목:
1. `README.md` 작성 (기획서 6단계 결과물)
2. 시제품 패키징 (exe 등). 미수행. 필요 여부 사용자 결정 필요
3. 사용자 승인 (6단계 마감)
4. 패키징 전 1차 수정 (UI 및 기능). 수정 지시사항은 기획 에이전트가 이 문서를 기준으로 작성 예정

## 8-1. 1차 수정 작업 규칙 (기획 에이전트 참고)

- 수정 지시는 이 문서와 `docs/PROJECT_PLAN.md`, `docs/GEAR_SPECS.md`를 근거로 작성
- 장비 기능은 `docs/GEAR_SPECS.md` 화이트리스트 내에서만 추가 (없는 기능 임의 생성 금지)
- 수정 후 필수 검증: 자동 테스트 39/39, 브라우저 E2E 13/13 회귀 확인 후 결과를 `worklogs/YYYY-MM-DD/`에 기록
- 수정 작업 중 DB(`data/soundcraft.db`)는 변경하거나 삭제하지 않음 (검증은 임시 DB 사용)

---

## 9. 작업 이력

| 날짜 | 내용 |
| :--- | :--- |
| 2026-11-13 | 0~4단계 구현 및 검증 |
| 2026-12-04 | 5단계 코드 작성 (브라우저 검증 전 중단), 인수인계 문서 작성 |
| 2026-12-17 | 5단계 검증 (단위, API, 재시작, E2E), 날짜 폴더 통합, 본 요약 문서 작성 |
| 2026-12-17 | 5단계 잔여 작업 구현: 노브 회전 갱신, 피드백 값 별도 저장, 장비 탭 상태 유지 및 덮어쓰기 선택 |
| 2026-12-17 | 6단계 구현: test_ui 수정, 오류 처리(503/404/400), run.bat, 사용자 매뉴얼, 자동 테스트 39/39, E2E 13/13 |
| 2026-12-17 | 본 문서 상태 갱신 (6단계 구현 반영, 남은 항목 및 1차 수정 규칙 추가). 기획 에이전트 검토용 |
