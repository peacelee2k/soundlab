# SoundLab 프로젝트 인수인계 문서 (PROJECT_HANDOFF.md)

> **최종 갱신일:** 2026-12-18 (Vercel + Neon Postgres 공개 배포 반영)
> **프로젝트 루트:** `C:\Antigravity\261113`
> **공개 저장소:** https://github.com/peacelee2k/soundlab (main)
> **공개 데모 주소:** https://soundlab-tau.vercel.app
> **현재 상태:** Vercel + Neon(Postgres) 공개 배포 완료. 가입/로그인, 곡 분석(단일 AI 호출 + JSON 스키마 정제), 대표 사운드→스튜디오 AI 추천 연동, 라이브러리/엑셀, 내 장비 등록(`gear_*` Postgres 이관)까지 동작.
> **재작업 요청 프롬프트:** `"PROJECT_HANDOFF.md 읽고 이어서 진행해줘"`

---

## 0. 2026-12-18 최신 변경 요약 (이 절을 먼저 확인)

- **Vercel + Neon(Postgres) 공개 배포 (`SOUNDCRAFT_PUBLIC=1`, `SOUNDCRAFT_DB_BACKEND=postgres`):**
  - `app/db/pg_adapter.py` (`pg8000`) 및 `insert_id()`(`RETURNING id`)로 가입/로그인, 분석 저장, 라이브러리, 내 장비(`gear_profiles`/`gear_modules`/`gear_params`/`gear_sources`) 모두 Neon Postgres에서 동작.
  - 서버 AI 키 호출만 차단하고, 사용자 본인 키(Gemini, OpenAI, Anthropic, 피클)로 검색·AI 추천·장비 조사 지원.
  - `vercel.json`에 `maxDuration: 120` 설정.
- **AI 호출 안정화 및 스튜디오 연동:**
  - `app/core/analyzer.py`: 시스템 프롬프트에 명시적 JSON 스키마 추가, `_text()`/`_section()`/`_sanitize_key_sounds()`/`_sanitize_notes()`로 느슨한 Gemini JSON 응답의 `ValidationError` 방지, Gemini 타임아웃 90초.
  - `app/core/recipe_generator.py` 및 `app/core/gear_research.py`: 기본 타임아웃 90초로 통일.
  - `app/static_v2/assets/studio.js`, `ai_recipe.js`: 검색 결과 대표 사운드의 `이 사운드 스튜디오에서 구현` 클릭 시, 고정 템플릿이 없는 AI 생성 `sound_id`도 404 에러 대신 안내 문구와 함께 하단 AI 추천 시작값 설명칸에 자동 채움.
- **이름:** SoundCraft → **SoundLab**. 화면, 제목, CLI, User-Agent, README에 반영. 내부 식별자(`soundcraft.db`, `SOUNDCRAFT_DB_PATH`, `SOUNDCRAFT_PORT`)는 기존 데이터와 연결을 위해 그대로 둠.
- **장비 등록 화면** (`app/static_v2/gears.html`, `assets/gears.js`): 조사 → 초안 확인 → 체크 후 저장 → 목록 → 삭제.
- **사용자 API 키 입력:** 음악 검색, 내 장비, 사운드 스튜디오(AI 추천)에서 제공자와 키를 입력해 요청할 수 있음. 키는 요청 본문에만 쓰이고 저장되지 않으며, 요청 후 입력칸을 비움.
  - `POST /api/v2/recipe/generate`: 사용자 키가 있으면 비로그인 허용. 키 없으면 로그인 필요, 서버 기본 제공자만 사용.
  - `POST /api/gears/research`: 사용자 키가 있으면 4개 제공자 모두 허용. 서버 키는 피클만 대상.
- **예시 화면** `sample.html` + `assets/sample.js` + `assets/sample_analysis.json`: API 호출 없이 고정 예시만 표시. 직접 작성한 예시이며 실제 AI 응답이 아니라고 화면에 표시.
- **테스트:** 전체 243개 통과. 신규 `tests/test_sample_and_keys.py`, `tests/test_recipe_api.py`의 사용자 키 테스트, `tests/test_gear_research.py`의 정책 변경 반영. 실제 AI 호출은 모두 모킹.
- **브라우저 검증:** 키 페이로드 전달, 요청 후 입력칸 비움, 예시 화면의 AI 경로 미호출, 메뉴 링크를 Playwright로 12개 항목 확인.
- **미결정·남은 일:** 6번 참고. 제출 README는 과제 양식(`C:\Users\82108\Downloads\README.md`) 순서로 작성됨. PMS 제출은 사용자가 직접 진행.

---

## 1. 프로젝트 핵심 정보 및 작업 원칙

- **프로젝트명:** SoundLab (구 SoundCraft)
- **목표:** 음악의 특징을 5대 차원(화성, 리듬, 악기, 사운드 질감, 프로덕션)으로 분석하고, 사용자가 실제 보유한 장비(Ableton Live 12 Lite, Kurzweil PC3, Native Instruments Guitar Rig 7 Player 무료 버전)로 같은 사운드를 직접 만들 수 있도록 돕는 로컬 웹앱.
- **작업 원칙**
  1. 한 번에 한 단계씩 진행하고, 단계별 검증 후 사용자 승인을 받아 다음 단계로 진행.
  2. 작업 일지와 테스트 결과는 날짜별 폴더 `worklogs/YYYY-MM-DD/`에 저장.
  3. 소스는 날짜별로 복제하지 않고 `app/` 한 곳에서만 관리.
  4. 신뢰성 우선: 검증된 사실 `[FACT]`, 추정 `[INFERRED]`, 미확인 `[UNVERIFIED]`를 구분하고 출처를 명시.
  5. 화이트리스트 준수: 장비에 없는 기능이나 유료 플러그인을 임의로 만들지 않음 (`docs/GEAR_SPECS.md`).
  6. 사운드 레시피 값은 근거 등급으로 구분한다. 확인된 값은 `verified`(출처 URL 필수), 추정 값은 `estimated`(근거 문장 필수)로 표시하고 화면에 드러낸다. 근거가 없는 값은 만들지 않으며 `unset`(값 미지정)으로 둔다. (2026-12-18 사용자 승인, `docs/MUSIC_RESEARCH_UPGRADE_PLAN.md` 1장)

---

## 2. 완료된 작업 요약

### 0~4단계 (완료)
- **0단계:** Git 초기화, 런타임 점검, 기획서 `docs/PROJECT_PLAN.md`. UI 테스트 표준은 Python Playwright(Chrome 채널).
- **1단계:** 데이터 수집(`app/core/collector.py`: MusicBrainz, Wikipedia), 5대 차원 모델(`app/core/models.py`), 멀티 LLM 분석(`app/core/analyzer.py`). 3개 장르 검증 완료.
- **2단계:** 장비 기능 화이트리스트(`docs/GEAR_SPECS.md`), 장비별 레시피와 피드백 튜닝(`app/core/gear_mapper.py`). 단위 테스트 통과.
- **3단계:** FastAPI 서버(`app/main.py`), 스튜디오 랙 UI, 270도 노브(`knob.js`), E2E 검증 완료. (이후 v2 화면으로 교체됨)
- **4단계:** 곡 검색 API(`app/api/search.py`), 검색 → 분석 카드 → 사운드 구현 흐름 E2E 통과.

### 5단계: 사용자 편집, 저장, 라이브러리, 엑셀 (완료)
- **DB:** SQLite (`data/soundcraft.db`, 환경변수 `SOUNDCRAFT_DB_PATH`로 변경 가능). 테이블 `tracks`, `saved_recipes`, `param_overrides`(AI 추천값과 사용자 값 분리 저장). 곡 메모, 사운드 메모 지원.
- **API:** 저장, 목록, 상세, 곡 메모, 사운드 메모, 삭제, 중복 확인, 엑셀 내보내기 (`app/api/library.py`).
- **엑셀:** openpyxl 3시트 (곡 개요, 5대 분석, 사운드 레시피). 수정된 행 강조, `수정 여부` 열(`수정됨` / `AI 추천값`), `=+-@` 시작 문자열의 수식 방지.

### v2 화면 (`/` 루트로 교체 완료)
- **구조:** `app/static_v2/` (index, auth, search, studio, library 및 `assets/` JS/CSS). 백엔드는 `app/v2/` (`store.py`, `api.py`, `cli.py`, `ranges.py`).
- **기능**
  - 가입/로그인 (인증 없는 가입 방식, 관리자는 CLI로 지정: `python -m app.v2.cli grant-admin <이메일>`).
  - 편집 모드: `theme.*`, `texts.*` 키를 화면에서 수정. 모든 `texts.*` 키는 `DEFAULT_CONFIG`에 있어야 하며 테스트로 확인.
  - 검색 결과의 분석과 공식 데이터 크레딧, 대표 사운드 카드. 분석 결과는 세션에 저장하고 로그인 시 서버에도 저장(`v2_analyses`, 사용자당 1건).
  - 스튜디오: 노브 조작, 방향키와 더블클릭 복귀, 피드백 4종(`too_harsh`, `too_muddy`, `lacks_sustain`, `too_dry`), 바뀐 값만 수정값으로 기록, 기본값으로 되돌리기, 중복 확인 후 덮어쓰기 저장, 사운드 메모.
  - 라이브러리: 목록, 상세, 곡/사운드 메모, 곡·사운드 삭제, 전체/곡별 엑셀.
  - 장비별 노브 범위(`app/v2/ranges.py`): Guitar Rig(0~10, %), Kurzweil(0~127), Ableton Saturator/Drive(0~36 dB)는 spec. 나머지 단위는 estimated로 표시.
- **루트 전환:** `/`, `/v2/` 모두 v2 화면. `app/main.py`에서 레거시 마운트를 제거하고 `app/static/` 폴더를 삭제함.

### AI 추천 시작값 레시피 (2026-12-17, 완료)
- **목적:** 사용자가 설명한 사운드를 보유 장비로 비슷하게 구현할 **추천 시작값**을 AI가 제안. 원곡 실제 설정이 아님(라벨 고정 표시).
- **구성**
  - `app/core/gear_whitelist.py`: 장비·모듈·파라미터 허용 목록 (검증 단일 출처)
  - `app/core/recipe_validator.py`: 허용 목록·범위·enum 검증. 통과한 값만 채택 (`ready` / `partial` / `error`)
  - `app/core/recipe_generator.py`: 프롬프트 구성, 프로바이더(gemini, openai, anthropic) 호출, 실패 코드 분류
  - `app/v2/api.py`: `POST /api/v2/recipe/generate` (로그인 필수, 설명 1~1000자, 공식 자료는 서버가 고정)
  - `app/static_v2/studio.html` + `assets/ai_recipe.js`: 스튜디오 하단 "AI 추천 시작값" 패널
- **실제 AI 호출 확인 (Gemini, 2026-12-17):** `ableton` 장비 설명 → `ready`. 모델 `gemini-3.5-flash` 사용 (`gemini-2.0-flash`는 404).
- **미확인:** OpenAI/Anthropic 프로바이더 실호출 (키 없음), 추천 결과의 음향적 적절성.
- 상세: `worklogs/2026-12-17/worklog_ai_recipe.md`

### 사운드별 레시피 구조 (구조만 완료, 값은 미지정)
- `app/core/sound_recipes.py`: 대표 사운드 5종 × 장비 3종 슬롯. 기본 상태는 모두 `unset`.
- `fuzz_chorus_guitar`는 기존 `GearMapper` 값을 그대로 쓰며 `ready` 상태.
- **API:** `GET /api/v2/sounds`, `GET /api/v2/sound-recipe?sound_id&gear`.

### 6단계: 통합 점검, 실행, 매뉴얼 (2026-12-18, 문서/코드 점검 완료, 테스트 미실행)
- `index.html`의 자기 참조 "기존 화면" 링크 제거.
- `run.bat`: 브라우저 열기를 서버 기동 후 약 3초 뒤로 지연.
- `docs/USER_MANUAL.md`: v2 화면 문구 기준으로 재작성 (v1 문구 제거).
- `README.md`: v2 구조, 실행, 테스트 명령, 알려진 제약으로 갱신.
- 상세: `worklogs/2026-12-18/worklog_phase6.md`

---

## 3. 검증 상태

- **전체 테스트 (2026-12-18, 최신):** 243개 통과. 명령: `python -m unittest discover -s tests -p "test_*.py"`
- **이전 기록 (2026-12-17):** 116개 통과 (워크로그 기록)
  `python -m unittest tests.test_v2 tests.test_v2_parity tests.test_recipe_api tests.test_ai_recipe_ui tests.test_recipe_validator tests.test_recipe_generator tests.test_analyzer tests.test_gear_mapper tests.test_library tests.test_error_handling tests.test_ui tests.test_integration tests.test_library_ui`
- **테스트 파일**
  - `tests/test_v2.py`, `tests/test_v2_parity.py`: v2 라우팅, 편집, 피드백, 저장, 삭제, 엑셀, 사운드 레시피
  - `tests/test_recipe_api.py`(7), `tests/test_ai_recipe_ui.py`(E2E 3): AI 추천 API와 UI (AI는 모킹)
  - `tests/test_recipe_validator.py`(19), `tests/test_recipe_generator.py`(24): 검증기, 생성기
  - `tests/test_library.py`, `tests/test_library_ui.py`, `tests/test_error_handling.py`, `tests/test_analyzer.py`, `tests/test_gear_mapper.py`
  - `tests/test_ui.py`, `tests/test_integration.py`: v2 기준 E2E
- **미검증 / 한계**
  - 색감과 레이아웃은 사람이 직접 확인해야 함 (스크린샷은 `tests/*.png`).
  - 외부 검색 API (MusicBrainz, Wikipedia)가 간헐적으로 503을 반환하여 일부 테스트가 간헐 실패할 수 있음. 외부 의존.
  - 6단계 변경(`index.html` 링크, `run.bat` 지연)은 실행 확인하지 않음.
  - `requirements-dev.txt`의 `httpx2==2.18.1` 패키지 존재 여부 미확인.

---

## 4. 알려진 이슈 / 주의점

1. **라이브러리 인증 (2026-12-18 확인 완료):** `/api/library/*` 전체에 `require_library_user`가 붙어 있어 비로그인 호출은 401. 저장소 계층은 `owner_user_id`로 데이터를 나누며, 다른 계정의 곡 조회와 삭제는 404. 임시 DB 두 계정 교차 검증으로 확인함. 이전에 "인증 없음"으로 적힌 문서는 틀린 기록.
2. **포트 8000의 옛 서버 (PID 21420)** 가 이전 코드를 서빙 중일 수 있음. 확인 후 재시작 필요.
3. **사운드 레시피 값 미지정:** 대표 사운드 5종은 `unset`. 사용자가 값을 제공해야 `app/core/sound_recipes.py`의 `gears[장비].chain`에 채울 수 있음.
4. **레시피 엔진 한계:** `fuzz_chorus_guitar` 외에는 실제 레시피가 없음.
5. **실제 장비 값 검증:** 노브 값 중 estimated 표시 항목은 장비 매뉴얼로 확인되지 않은 추정치.
6. **Windows 한글 출력:** PowerShell에서 한글 출력이 깨지므로 `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8` 설정 권장.
7. **Gemini 모델 운영:** 모델명이 자주 바뀌고 503 과부하가 잦음. 404 발생 시 `ListModels`로 현재 모델 확인.
8. **Git 상태:** 최근 커밋 `4091d22`(main, origin에 push 완료). 커밋은 사용자 요청 시에만 진행.
10. **장비 조사 실호출 (2026-12-18 완료):** 피클로 `Ableton Live 12 Lite Saturator` 1회 호출. 서비스와 HTTP 경로 모두 모듈 1개, 파라미터 6개(verified 4, estimated 2). 자동 테스트는 여전히 모킹.
11. **라이브러리 인증 (2026-12-18 확인 완료):** 로그인 검사와 사용자별 분리가 적용되어 있음.
12. **서버 키 AI 일일 한도 (2026-12-18 구현):** 로그인 사용자별 하루 기본 20회(`SOUNDCRAFT_SERVER_AI_DAILY_LIMIT`). 곡 분석(`analysis`), 장비 조사(`gear_research`), AI 추천(`recipe`) 각각 따로 셈. 사용자 키 호출은 차감하지 않음. 초과 시 HTTP 429와 안내 문구. 저장은 `v2_server_ai_usage` 테이블(`store.consume_server_ai`, UTC 날짜). 테스트 `tests/test_daily_limit.py`.
13. **공개 접속 남은 일:** 쿠키 `Secure`는 환경변수 `SOUNDCRAFT_COOKIE_SECURE=1`로 켬(2026-12-18 구현, 기본은 로컬 HTTP 호환을 위해 끔). HTTPS 배포 시 반드시 1로 설정. 배포 방식과 공개 주소는 아직 미정. 한도와 인증은 적용됨.
9. **기존 설계 문서의 경로:** `docs/*.md`와 과거 워크로그의 `app/static/` 언급은 과거 기록. 현재 구조는 이 문서와 `README.md` 기준.

---

## 5. 파일 맵 (현재 기준)

| 분류 | 파일 | 설명 |
| :--- | :--- | :--- |
| 기획 | `docs/PROJECT_PLAN.md` | 전체 기획서 |
| | `docs/GEAR_SPECS.md` | 장비 화이트리스트 |
| | `docs/USER_MANUAL.md` | 사용자 매뉴얼 (v2 기준, 2026-12-18) |
| | `docs/UI_UX_REDESIGN_PLAN.md`, `docs/ADMIN_DASHBOARD_PLAN.md`, `docs/UPGRADE_ROADMAP.md`, `docs/DEVELOPMENT_SUMMARY.md` | 설계, 로드맵, 요약 |
| 엔트리 | `app/main.py` | FastAPI 진입점. v2 라우터 등록, `/v2`와 `/`에 `static_v2` 마운트 |
| | `app/config.py` | 환경 설정, `.env` 로더 |
| 분석 | `app/core/collector.py` | MusicBrainz, Wikipedia 수집기 |
| | `app/core/analyzer.py` | 5대 차원 분석 |
| | `app/core/models.py` | Pydantic 모델 |
| | `app/api/search.py` | `POST /api/search` |
| 레시피 | `app/core/gear_mapper.py` | 장비 3종 Fuzz 레시피와 피드백 튜닝 |
| | `app/core/sound_recipes.py` | 사운드별 레시피 템플릿 (대부분 unset) |
| | `app/core/gear_whitelist.py` | 장비 허용 목록 (검증 기준) |
| | `app/core/recipe_validator.py` | 레시피 검증 |
| | `app/core/recipe_generator.py` | AI 추천 시작값 생성 |
| 라이브러리 | `app/db/database.py`, `models.py`, `repository.py` | SQLite 스키마와 CRUD |
| | `app/api/library.py` | 저장, 목록, 메모, 엑셀 API (인증 없음) |
| | `app/core/excel_exporter.py` | 엑셀 3시트 생성 |
| | `app/api/recipe.py` | 레거시 레시피 API (`/api/recipe/fuzz`, `/tune`) |
| v2 백엔드 | `app/v2/store.py` | v2 스키마, 세션, 사이트 설정 |
| | `app/v2/api.py` | `/api/v2` (인증, 분석 저장, 사운드 레시피, AI 추천, 사이트 편집) |
| | `app/v2/ranges.py` | 장비별 노브 범위 |
| | `app/v2/cli.py` | 관리자 지정 CLI |
| v2 프론트 | `app/static_v2/` | index, auth, search, studio, library, gears, sample 및 `assets/` |
| 장비 등록 | `app/static_v2/gears.html`, `assets/gears.js`, `app/api/gears.py` | 조사, 초안 확인, 저장, 목록, 삭제 |
| 예시 | `app/static_v2/sample.html`, `assets/sample.js`, `assets/sample_analysis.json` | 키 없이 보는 고정 예시 (AI 호출 없음) |
| 테스트 | `tests/*.py` | 3번 항목 참고 |
| 일지 | `worklogs/2026-12-17/` | 1~5단계, v2, AI 추천 일지와 결과 |
| | `worklogs/2026-12-18/worklog_phase6.md` | 6단계 점검 일지 |
| 데이터 | `data/soundcraft.db` | 실제 DB (테스트에서 사용 금지) |

---

## 6-1. 사운드 레시피 채우기 방향 (2026-12-18 논의, 미구현)

### 사용자 결정 사항 (승인됨)
- **원칙 변경:** 원칙 6("음향 근거가 없는 값은 추정으로 채우지 않음")을 **"추정값은 근거 등급과 `estimated` 표시를 붙여 허용"**으로 바꾸는 데 동의함. 단, 본 문서 1번 원칙 6과 `sound_recipes.py` 상단 주석은 아직 원문 그대로이므로 구현 단계에서 함께 고쳐야 함.
- **방식 A 선택:** AI 추천 기능으로 초안을 생성하고, 검증을 통과한 값만 채택. 추측 근거를 함께 기록.
- **방식 A 전제:** 사운드 목록은 곡마다 달라져야 함. 고정 5종 x 3장비 구조는 모든 곡에 맞지 않음 (아래 "현재 구조에 대한 사실" 참고).

### 현재 구조에 대한 사실 (코드 확인, 2026-12-18)
- `app/core/sound_recipes.py`의 `SOUND_TEMPLATES`는 고정 5종이며, 곡과 무관하게 항상 같은 목록임. 장비 3종(`guitar_rig`, `ableton`, `kurzweil`)과 곱하면 15칸이 모두 `unset`.
- `fuzz_chorus_guitar`는 `SOUND_TEMPLATES`에 없고 `list_sounds()`에서 따로 추가되며, 3개 장비 모두 `ready`. 따라서 채워야 할 칸은 **15개**이며 "나머지 12칸"이 아님.
- 곡별 사운드는 `app/core/analyzer.py`의 장르 분기(`is_grunge`, `is_funk_disco`, `is_synthpop`, 그 외)에서 만들어짐. 분기별로 1~2개씩 `key_sounds`가 나옴. 그 외 곡은 `main_melody_instrument` 1개.
- 템플릿과 곡 사운드는 `sound_id` 문자열로만 연결됨. 템플릿이 그 곡을 위해 만들어진 것은 아님.
- AI 분석 프롬프트(`generate_analysis_prompt`)는 사운드 ID 목록을 제한하지 않아서 출력이 매번 달라질 수 있음.

### 사용자 요구: 장르 기반이 아니라 곡 자료 기반으로 요소를 판단
- 수집 범위를 넓힌 뒤, 수집된 자료를 근거로 곡마다 들리는 사운드 요소를 뽑는 방향으로 정함.
- 요소 추출 결과는 고정 스키마로 받음. 예: `{sound_name, instrument, evidence_source, evidence_level, language}`.

### 자료 조사 결과 (2026-12-18, 샘플 8곡 + 다국어 확인)
조사는 조회 스크립트로만 수행했고 저장소 코드는 바꾸지 않음. 샘플은 미국, 한국, 독일, 아이슬란드 곡 위주이며 통계로 쓰기에는 부족함.

| 자료원 | 확인 결과 |
| :--- | :--- |
| MusicBrainz 녹음 태그 | 일부 곡만 태그 있음 (Dynamite, Autobahn). 크레딧은 공개 조회에서 확인되지 않음 |
| MusicBrainz `artist-rels` | 6곡 모두 0건. 연주자·프로듀서 관계 없음 |
| MusicBrainz 503 | 조회 빈도가 높으면 자주 발생. 재시도와 간격 필요 |
| Wikipedia 영어 곡 문서 | 본문과 `Personnel` / `Credits and personnel` 절이 있음. 악기 이름이 구체적으로 나옴 (예: Billie Jean의 Yamaha CS-80, E-mu Emulator, Lyricon). 가장 유용한 자료원 |
| Wikipedia 곡 문서 없음 | Get Lucky는 앨범 문서로 리다이렉트, Zombie는 곡 문서 없음 |
| Wikipedia 429 | 연속 조회 시 자주 발생. 간격과 재시도 필요 |
| Wikipedia 다국어 (ko, ja, de, pt) | 검색 200 확인. Dynamite, Billie Jean, Autobahn, Garota de Ipanema 문서 검색됨. sw(스와힐리어)는 결과 빈약 |
| Discogs API | 401. 개인 토큰 발급 후 사용 가능 (가장 유용한 크레딧 자료원으로 판단) |
| Reddit 검색 JSON | 403. 비인증 접근 차단. OAuth 앱 등록 필요 |
| SecondHandSongs | 403. 봇 차단 |

### 외부 호출 현황 (2026-12-18 갱신)
- `app/core/collector.py` 공개 API(MusicBrainz, Wikipedia): 429, 502, 503, 504와 네트워크 오류만 최대 2회 재시도하고 `Retry-After`를 따른다. 403은 재시도하지 않는다. 같은 URL은 10분 캐시한다 (`tests/test_collector_retry.py` 7개).
- 실제 응답 확인 시점에는 두 API 모두 200이었다. 과거 503, 429는 간헐적 장애로 본다. 로그가 없어 발생 시각과 URL 기록은 없다.
- `tests/test_analyzer.py`는 외부 API를 호출하지 않고 고정 픽스처를 쓴다.
- 장비 AI 조사(`/api/gears/research`)는 피클 게이트웨이만 허용한다. 다른 provider 요청은 400으로 거절한다. 실행 스크립트도 `pickle`로 고정했다.
- 유료 호출 상한 가드(`paid_guard`)는 임시 작업용이며 저장소에 포함하지 않는다. 피클 호스트 외 차단, 호출 수 상한 4회, 응답 usage 기준 토큰 집계.
- 분석과 장비 조사 피클 요청에 `max_tokens`를 설정했다(분석 8000, 장비 6000). 이전에는 추론 토큰이 본문을 잘라 모듈이 0개로 나왔다.

### 커뮤니티 글 수집에 대한 판단
- 인증 없는 웹 긁기는 대부분 차단되며 약관상 허용되지 않는 경우가 많음.
- 정식 API가 있는 곳만 사용: Discogs(토큰), Reddit(OAuth 앱). 포럼 본문 크롤링은 하지 않음.
- 자료가 없는 곡은 추정 레시피를 만들지 않고 `UNVERIFIED`로 표시하며, 사용자 입력을 받음.

### 완성까지 남은 일 (2026-12-18 갱신)

**현재 완료된 것**
- 곡 분석: 피클 실경로 정상(분석 응답 누락 섹션 보정, 자료에 있는 제작진 값 보정, `max_tokens` 8000).
- 장비 조사: 피클 실경로 정상. 7가지 경우(하드웨어, 플러그인, DAW, 가상악기, 앰프, 한글 입력, 없는 장비) 모두 응답. 잘린 JSON 모듈 단위 복구. 근거 URL 본문 검증 후 미확인은 `estimated`로 낮춤.
- 수집: 공개 API 재시도(429/502/503/504), 10분 캐시, 403 미재시도.
- 회귀: 26개 모듈 전체 통과.

**남은 일 (우선순위 순, 예상 소요는 작업 단위 기준)**
1. 장비 저장을 실DB 사용자 계정에 연결하고 목록/삭제까지 확인. (작음)
2. 곡 분석 나머지 섹션(harmony, rhythm, instruments, sound) 샘플 검토 및 빈 값 원인 확인. 현재 샘플 2곡은 producer만 확인. (중간)
3. 장비 검증 한계 보완: 값 범위와 맥락까지는 보지 않음. 근거 본문에서 설명 문장 확인 추가 여부 결정. (중간)
4. 화면 연결: 장비 조사 결과를 화면에서 보여주고 확인 후 저장하는 흐름. 현재 화면 미구현. (큼)
5. 곡 분석 결과의 `key_sounds` 빈 값 기준 점검(자료 부족 안내 문구 포함). (작음)
6. 6단계 마감 점검: `run.bat` 실행, 홈 화면 링크, 매뉴얼 문구 실제 화면 대조. (작음)
7. 보안 항목 4-1: 라이브러리 API 인증 적용 여부 확인. 이미 `require_library_user`로 장비 API에는 적용됨. 나머지 라이브러리 경로 점검. (작음)
8. Git 커밋: 변경 사항을 커밋할지 사용자 결정. (사용자 결정)

**판단 기준**
- 1~3, 5, 6, 7은 무료 작업으로 끝낼 수 있습니다.
- 2, 3은 피클 호출 검증이 필요할 수 있습니다. 호출은 곡당 1회, 장비당 1회 기준입니다.
- 4(화면)는 가장 큰 작업입니다. 완성 기준에 포함되면 별도 계획이 필요합니다.

**완성 추정**: 4번 화면을 제외하면 작은 작업 위주로 약 6~8단계입니다. 화면까지 포함하면 여기서 한 단계가 더 큽니다.

### 사용자 입력 필요 (미결정)
1. **화면 연결(4번) 포함 여부.** 완성 기준에 넣을지 결정 필요.
2. **Git 커밋 여부.**
3. **Discogs 토큰, Reddit OAuth.** 제외 가능. 현재 기본은 제외.
4. **사운드 레시피 값 제공.** 대표 사운드 5종 파라미터를 주시면 `sound_recipes.py`에 채웁니다.
5. **포트 8000 서버 재시작 여부.**
6. **시각 확인(색감, 레이아웃).**

### 개발 후속
1. 6단계 점검 후 테스트 재실행 (`run.bat` 실행, 홈 화면 링크, 매뉴얼 문구 실제 화면 대조).
2. `requirements-dev.txt`의 `httpx2` 패키지 존재 확인.
3. 사운드별 레시피 확장 후 대표 사운드 "구현" 흐름 E2E 추가.
4. ~~외부 검색 API 재시도 또는 캐시로 간헐 실패 완화~~ (완료: `collector.py` 재시도와 캐시)

### 2026-12-18 작업 기록 (피클 실경로 검증 포함)
- 유료 호출은 피클 게이트웨이만 사용. 다른 provider 경로는 장비 조사에서 차단.
- 임시 가드(`paid_guard`, 저장소 밖 `%TEMP%\opencode`)로 실행별 호출 수와 토큰을 기록. 실행마다 가드가 새로 시작되어 전체 누계는 집계되어 있지 않음. 실행별 값은 각 실행 로그에 있음.
- 2026-12-18 작업 중 피클 호출은 실행 기준 대략 15회 전후(장비 조사, 곡 분석, 원문 확인 포함). 실행별 usage 합계는 대략 수만 토큰 단위.
- 장비 조사 경우의 수 배치(7건) 결과: 모듈 0~9개. `verified`는 DS-1, Ableton 일부에서만 나옴. 나머지는 `estimated`.
- 곡 분석 샘플(Get Lucky, Zombie): `producer` 자료 보정 후 정상. `key_sounds` 0은 자료 부족 곡 기준.
- 장비 조사 원문 일부(Ableton, Serum 잘림 사례, Guitar Rig 원문)는 임시 파일로 저장됨. 곡 분석 응답 원문은 저장하지 않음. 재현 시 피클 호출이 필요함.

### 임시 파일 위치 (저장소 밖, 재현용)
- `C:\Users\82108\AppData\Local\Temp\opencode\`: `paid_guard.py`(호출 가드), `batch_matrix.py`(경우의 수 배치), `gear_e2e.py`(장비 조사 e2e), `paid_run.py`(곡 분석 샘플).
- `C:\Users\82108\AppData\Local\Temp\matrix_report.json`: 마지막 배치 결과.

---

## 7. 재작업 시 실행 지시 (Agent Instructions)

새 세션에서 `"PROJECT_HANDOFF.md 읽고 이어서 진행해줘"`라고 요청받으면:

1. 본 문서를 읽고 "현재 상태"를 확인합니다. 0~6단계는 구현 완료, 6단계 테스트 재실행은 미수행 상태입니다.
2. 보안 이슈(4-1)와 사운드 레시피 값 제공 여부를 사용자에게 확인합니다. 제공되지 않았다면 임의로 값을 채우거나 인증 구조를 바꾸지 않습니다.
3. 변경 후에는 위 "3. 검증 상태"의 전체 테스트 명령을 실행하고, 결과를 `worklogs/YYYY-MM-DD/`에 기록합니다.
4. 레거시 `app/static/`은 삭제되었습니다. 복구가 필요하면 `%TEMP%\soundcraft_legacy_static_backup`에서 복사합니다. (Windows 임시 폴더는 재부팅이나 정리로 사라질 수 있음)
