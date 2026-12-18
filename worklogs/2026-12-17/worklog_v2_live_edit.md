# 작업 일지: /v2 구현 (실시간 편집 + 인증 없는 가입)

> 날짜: 2026-12-17
> 승인 사항: 가입은 인증 없이 진행. 2차 답변의 관리자 CLI/TOTP/SMTP 결정 요청은 취소.
> 원칙: `app/` 기존 MVP 코드와 기존 테이블(tracks, saved_recipes, param_overrides)은 변경하지 않음.

## 1. 변경 파일
- 신규 백엔드: `app/v2/store.py`, `app/v2/api.py`, `app/v2/cli.py`, `app/v2/__init__.py`
- 신규 프론트: `app/static_v2/index.html`, `app/static_v2/auth.html`, `app/static_v2/assets/app.css`, `app/static_v2/assets/app.js`, `app/static_v2/assets/fonts/*.woff2`
- 수정: `app/main.py` (v2 라우터 등록, `/v2` 마운트를 `/` 마운트보다 앞에 배치)
- 신규 테스트: `tests/test_v2.py`
- 신규 DB 테이블(v2_ 접두사만): `v2_users`, `v2_sessions`, `v2_site_config`, `v2_site_history`

## 2. 기능
- 가입: 이메일/비밀번호/표시 이름, 이메일 인증 없음. 이메일 중복 409, 비밀번호는 8자 이상, 비밀번호가 이메일 아이디와 같으면 거부.
- 로그인/로그아웃: HttpOnly 세션 쿠키(14일), 토큰은 SHA-256 해시로 저장.
- 관리자: 가입 화면에서 지정 불가. `python -m app.v2.cli grant-admin <이메일>`로만 지정.
- 홈: 작업흐름 카드 제거, 검색창 + 칩만 남긴 단순 구성. 핑크(`#ff7fa3`)와 민트(`#5fcfb4`) 중심.
- 실시간 편집(관리자): 상단 "편집 모드" 토글 → 텍스트/색상 요소 클릭 → 속성 패널 → 즉시 반영 → 600ms 후 자동 임시저장.
  - 게시: 임시저장본을 공개본으로 복사, 이전 공개본은 이력에 저장.
  - 변경 취소: 임시저장을 공개본으로 되돌림 (확인 창 후 실행).
  - 이력: 이전 게시본 목록, 불러오기는 임시저장으로만 들어가며 게시 전에는 방문자에게 반영되지 않음.

## 3. 검증
- 단위/API 테스트 `tests/test_v2.py` 9개 통과: 가입, 중복, 로그인 실패, 로그아웃, 비밀번호 규칙, 비관리자 편집 차단(403), 임시저장/게시/취소/이력 복원, 없는 이력 404, `/v2`와 `/` 정적 서빙.
- 기존 테스트 포함 전체 47개 통과 (`test_v2`, `test_analyzer`, `test_gear_mapper`, `test_library`, `test_error_handling`, `test_library_ui`).
- 브라우저(Playwright, 임시 DB, 포트 8003): 관리자 로그인 → 편집 토글 → 텍스트 수정 즉시 반영 → 게시 전 공개 API는 이전 값 → 게시 후 공개 API 새 값 → 색상 변경 → 변경 취소로 원복 → 이력 불러오기는 임시저장 상태로 표시. 요청 4xx/5xx 없음.
- 콘솔 404 1건을 확인했으나 원인 미확정 (대부분 favicon 요청으로 추정). 파비콘을 인라인 SVG로 지정해 요청을 없앰. 재확인 전.

## 3-1. 2차 이식: 검색과 스튜디오 (추가)
- `app/static_v2/search.html` + `assets/search.js`: 기존 `POST /api/search`를 그대로 호출. 결과는 화성/리듬/악기/사운드/프로덕션 5개 카드, 각 항목에 FACT/INFERRED/UNVERIFIED 뱃지와 출처를 표시.
- `app/static_v2/studio.html` + `assets/studio.js`: 기존 `GET /api/recipe/fuzz?gear=` 호출. 신호 체인 모듈 클릭 시 파라미터와 튜닝 팁 표시. 노브 값은 서버에 저장하지 않음(화면 전용).
- 편집 대상 확장: `texts.nav.*`, `texts.search.*`, `texts.studio.*` 키를 `DEFAULT_CONFIG`에 추가. 모든 페이지의 `data-edit="texts.*"` 키는 기본값이 있어야 함 (테스트로 검증).
- 검증:
  - 전체 테스트 49개 통과 (`test_v2` 11개 포함, 기존 테스트 포함).
  - Playwright(포트 8003): 스튜디오 모듈 5개 렌더링, 모듈 선택 시 파라미터 6개, gear 변경 시 재로드. 검색 "Smells Like Teen Spirit / Nirvana" 결과 카드 6개, 뱃지 15개. 콘솔 에러/4xx/5xx 없음.
  - 스크린샷: `docs/benchmark/v2_search.png`, `docs/benchmark/v2_studio.png` (시각 품질은 사용자 확인 필요).
- 미확인: 검색 결과의 실제 내용 정확도(외부 자료 의존), 노브 UI의 실제 감도, 모바일 레이아웃.

## 3-2. 3차: 노브(파라미터) 값 저장 연결 (추가)
- `studio.js`: 파라미터를 입력칸으로 변경. AI 기본값과 같은 값은 수정으로 기록하지 않음(서버의 `_normalize_overrides`가 동일 규칙으로 한 번 더 거름). 장비를 바꾸면 이전 수정값은 버림.
- 저장: 검색 화면이 `sessionStorage`에 보관한 분석 결과 + 수정값을 기존 `POST /api/library/save`로 전송. 분석 결과가 없으면 저장 버튼 비활성.
- 검증: Playwright로 검색 → 스튜디오 → 파라미터 변경 → 저장. DB에 tracks 1, saved_recipes 1, param_overrides 1(`Noise Gate / Threshold / ai=-48 / user=ZZ_TEST_VALUE`) 기록 확인.
- 테스트: `test_v2` 포함 전체 49개 중 `test_library_ui` 1건이 외부 검색 서비스 503으로 한 번 실패. 단독 재실행 2회 모두 통과. 외부 자료 서비스에 의존하는 테스트이므로 간헐 실패 가능성이 있음.

## 3-3. 4차: 라이브러리, 노브 UI, 메모 (추가, 요청 순서 1 -> 2 -> 3)
1. 라이브러리 화면 (`app/static_v2/library.html`, `assets/library.js`)
   - 기존 `GET /api/library` 목록, `GET /api/library/{id}` 상세(응답 키 `track`) 사용.
   - 곡 목록 필터, 사운드별 파라미터 수정값(AI 기본값 -> 사용자 값) 표시.
2. 노브 UI (`studio.js` `makeKnob`)
   - 숫자 파라미터는 노브로 표시. 드래그(세로), 휠, 방향키 조작. 더블클릭은 AI 기본값으로 되돌림(수정 기록 제거).
   - 숫자가 아닌 값(예: `Sinoid Fold`, `#169 Lead Guitar`)은 기존처럼 텍스트 입력.
   - 노브 값은 원래 값의 소수 자릿수로 반올림해 저장(부동소수 오차 제거).
3. 메모
   - 스튜디오 저장 바에 "사운드 메모" 입력 -> `POST /api/library/save`의 `recipe_memo`.
   - 라이브러리 상세에서 메모 수정 -> `PUT /api/library/recipes/{id}` (memo + 현재 수정값 전체. 수정값은 유지됨).
- 검증
  - Playwright 전체 흐름(포트 8003, 임시 DB): 검색 -> 스튜디오 노브 방향키 2회 -> 메모 입력 -> 저장 -> 라이브러리 목록 1건, 상세, 수정값 1건(`Threshold -48 -> -40`), 메모 수정 후 새로고침 유지, 필터 동작. 콘솔 오류와 4xx/5xx 없음.
  - 노브 더블클릭 초기화: 수정값 1 -> 0 확인.
- 테스트: 전체 50개 통과.
  - `test_v2`에 라이브러리 API 응답 구조 테스트 추가.
  - `test_v2`가 `SOUNDCRAFT_DB_PATH`를 매 테스트마다 자기 임시 DB로 되돌리고, 테스트 뒤 자기 데이터만 삭제하도록 함. 이전에는 다른 테스트 파일(`test_library_ui`)의 목록 개수를 바꿔 실패시켰음. 기존 테스트 파일은 수정하지 않음.
  - `test_library_ui`는 외부 검색 서비스(503)에 따라 간헐 실패 가능성 있음.

## 3-4. 5차: 장비별 노브 범위, 분석 결과 서버 저장, 화면 교체 판단
1. 장비별 노브 범위 (`app/v2/ranges.py`, `GET /api/v2/recipe-ranges?gear=`)
   - 출처 구분: `spec`(docs/GEAR_SPECS.md 명시: Guitar Rig 0~10, %; Kurzweil 0~127; Ableton Saturator Drive 0~36 dB), `spec+widened`(기본값이 범위 밖이면 확장), `estimated`(문서에 없는 단위 dB/ms/s/Hz/kHz 등 임시 범위).
   - 노브 아래에 "사양 기준 / 추정 범위" 표시. 추정 범위는 사양을 확인해야 함을 명시.
   - 기존 `/api/recipe/fuzz` 응답은 변경하지 않음.
   - 장비별 노브 수 확인(블록 클릭 기준): Guitar Rig 30, Ableton 18, Kurzweil 8.
2. 분석 결과 서버 저장
   - 테이블 `v2_analyses`(사용자당 최근 1건), `PUT/GET /api/v2/analysis` (로그인 필요).
   - 검색 성공 시 로그인 상태면 서버에도 저장. 스튜디오는 탭 세션이 비어 있으면 서버 저장본을 불러옴.
   - 브라우저 검증: 저장 확인, 세션 삭제 후 스튜디오에서 곡 정보 복원 확인.
3. 화면 교체 판단 (교체는 하지 않음)
   - 레거시에만 있는 기능: 원클릭 피드백 튜닝(`/api/recipe/tune`), 중복 확인 저장, 곡/사운드 삭제, 엑셀 내보내기, 대표 사운드 목록, 팩트 크레딧 카드, 빠른 테스트 샘플 칩, 곡 메모 저장(`PUT /api/library/{id}/memo`).
   - 기존 테스트 3개가 `/` 화면의 DOM ID에 직접 의존 (`test_ui.py`, `test_library_ui.py`, `test_integration.py`). 교체하면 이 테스트들이 깨짐. 테스트 파일은 수정 금지 원칙이므로 교체는 보류.
   - 교체 조건(권장): 위 레거시 전용 기능을 v2에 옮기고, 기존 테스트가 v2 기준으로 통과하거나 별도 대체 테스트가 생긴 뒤 교체.

## 3-5. 6차: 레거시 전용 기능 이식 + 대체 테스트 (화면 교체는 보류)
- 이식한 기능 (v2)
  - 피드백 튜닝 4종 (`too_harsh`, `too_muddy`, `lacks_sustain`, `too_dry`) -> `POST /api/recipe/tune`. 바뀐 값만 수정값으로 기록해 저장에 포함.
  - 저장 시 중복 확인 (`GET /api/library/check-duplicate`), 같은 사운드면 덮어쓰기 확인 후 `overwrite_recipe_id`로 저장.
  - "기본값으로 되돌리기" (수정값 전체 초기화).
  - 라이브러리: 전체 엑셀(`/api/library/export.xlsx`), 곡별 엑셀(`?track_id=`), 곡 삭제, 사운드 삭제.
  - 홈 샘플 칩 3곡 -> `search.html?title=&artist=` 자동 분석.
- 테스트
  - `tests/test_v2_parity.py` 신규 7개 (기존 테스트 파일은 수정하지 않음). 전체 실행 시 DB 스키마 보장(`init_db`)을 추가해 통과.
  - 브라우저 검증: 홈 칩 자동 분석, 피드백 -> 수정값 3개 -> 복원 -> 0개, 재저장 덮어쓰기, 엑셀 다운로드, 곡 삭제. 콘솔 오류 없음.
- 미이식 (레거시 전용으로 남음)
  - 팩트/공식 크레딧 카드, 대표 사운드 목록(key_sounds), 곡 메모(`PUT /api/library/{id}/memo`) 화면 연결.
- 화면 교체 보류 사유
  - 기존 `test_ui.py`, `test_library_ui.py`, `test_integration.py`가 `/` 화면의 DOM ID에 직접 의존. `/`를 v2로 바꾸면 깨짐. 테스트 파일 수정 금지 원칙과 충돌.
  - 외부 검색 서비스 의존 테스트(`test_analyzer`, `test_library_ui`)는 실행마다 간헐 실패.

## 3-6. 7차: 화면 교체 (`/` -> v2)
- 사용자 승인에 따라 루트(`/`)를 v2 화면으로 교체.
- 라우팅 (`app/main.py`)
  - `/v2` (v2 정적), `/` (v2 정적, 같은 파일). 레거시 화면은 `/legacy/`로 보존.
  - 레거시 HTML이 쓰는 절대 경로 `/css`, `/js`는 레거시 `static` 폴더에서 계속 제공.
- 이식 추가 (6차 이후)
  - 검색 결과에 공식 데이터 크레딧(`raw_facts_collected`), 대표 사운드(`key_sounds`) 카드 추가. 사운드마다 스튜디오로 이동하는 링크.
  - 라이브러리 곡 메모 저장 (`PUT /api/library/{id}/memo`).
- 테스트 재작성 (v2 DOM 기준)
  - `tests/test_ui.py`: 스튜디오 체인, 장비 전환, 노브 상세, 피드백, 콘솔 오류 없음. 포트 8005 (개발 서버 8000과 충돌 방지).
  - `tests/test_integration.py`: 홈 -> 검색 -> 5차원 -> 대표 사운드 -> 스튜디오 -> 피드백. 포트 8006.
  - `tests/test_library_ui.py`: 가입/로그인 -> 검색 -> 스튜디오 노브/메모/저장 -> 라이브러리 목록/상세 -> 사운드 메모 수정 -> 곡 메모 -> 엑셀 3시트, `수정 여부 = 수정됨` 확인. 포트 8002.
- 검증
  - 전체 61개 통과 (`test_v2`, `test_v2_parity`, `test_analyzer`, `test_gear_mapper`, `test_library`, `test_error_handling`, `test_ui`, `test_integration`, `test_library_ui`).
  - 외부 검색 API 의존 테스트(`test_analyzer`, `test_ui`, `test_integration`, `test_library_ui`)는 간헐 실패 가능.
- 주의
  - 개발 서버 `127.0.0.1:8000`에 PID 21420이 옛 코드로 떠 있음. 종료하지 않았음. 이 프로세스가 살아 있으면 `/`는 옛 화면을 보여줌. 재시작 필요.
  - 사운드 시연 범위: 대표 사운드별 구현은 현재 레시피 엔진이 `fuzz_chorus_guitar` 하나만 지원하므로, 사운드별 차이는 아직 없음.

## 3-7. 8차: 사운드별 레시피 구조 + 레거시 제거
- 사운드 레시피 구조 (`app/core/sound_recipes.py`)
  - 대표 사운드 5종(verse 클린 코러스, 신스 베이스라인, 뮤트 펑크, 신스 리드, 메인 테마)에 장비 3종 슬롯을 둠. 기본 상태는 모두 `unset`.
  - 값을 추정해 채우지 않음. 사용자가 사운드별 값을 주면 이 파일의 `gears[장비].chain`에 채움.
  - Fuzz 사운드(`fuzz_chorus_guitar`)는 기존 `GearMapper` 값을 그대로 사용 (`ready`).
- API (`app/v2/api.py`)
  - `GET /api/v2/sounds`: 사운드 목록과 장비별 상태 (6종).
  - `GET /api/v2/sound-recipe?sound_id&gear`: `ready` / `unset` / 404(없는 사운드) / 400(없는 장비).
- 스튜디오 (`studio.js`)
  - `?sound=<id>`가 있으면 해당 사운드 레시피를 로드. 없으면 기존 Fuzz 레시피.
  - `unset`이면 체인을 비우고 "레시피 값이 아직 지정되지 않았습니다" 안내, 저장 버튼 비활성화.
  - 버그 수정: 빈 체인에서 `select()`가 `block.module_name`을 읽다 실패하던 문제. 빈 체인이면 패널을 비움.
- 레거시 제거
  - `app/static/`(index.html, css, js 4개 파일) 삭제. 삭제 전 `%TEMP%\soundcraft_legacy_static_backup`에 복사 보관.
  - `app/main.py`에서 `/legacy`, `/css`, `/js` 마운트 제거. `/`는 `static_v2`.
  - 코드 의존 없음(테스트 포함) 확인 후 진행. 문서 속 레거시 경로 언급은 과거 기록이라 그대로 둠.
- 검증
  - 전체 63개 통과 (`test_v2_parity`에 사운드 레시피 및 레거시 404 테스트 2개 추가).
  - 브라우저(8009): `?sound=muted_funk_guitar` 안내 및 저장 비활성화, 오류 없음. `?sound=fuzz_chorus_guitar` 정상 로드.
- 남은 일
  - 사운드 5종의 장비별 값은 사용자 입력 대기 (`app/core/sound_recipes.py`).
  - 검색 결과의 대표 사운드 "구현" 링크는 `?sound=`로 이미 연결되어 있어 값이 채워지면 바로 동작.

## 4. 한계와 미확인
- 색상과 블록의 시각 품질은 사용자 브라우저 확인이 필요합니다 (이미지 검토 불가).
- 검색, 사운드 스튜디오, 노브 등 기존 기능은 `/v2`에 아직 이식하지 않았습니다. 현재 `/v2`는 홈, 로그인/가입, 편집 기반만 있습니다.
- 편집 가능한 항목은 현재 홈 텍스트, 색상(배경, 포인트 핑크, 포인트 민트, 글자색)으로 한정했습니다.
- 임시저장은 사이트 전역 1개 (사용자별 분리 없음). 관리자가 여러 명이면 마지막 저장이 덮어씁니다.
- 관리자 지정은 CLI 전용입니다. 서버 실행 중인 `8000` 포트 프로세스는 건드리지 않았습니다.

## 5. 다음 단계 (승인 시)
1. 검색/스튜디오 화면을 `/v2`에 이식하면서 편집 가능 요소 확장
2. 편집 항목 확장 (메뉴 이름, 버튼 문구, 칩 목록)
3. 임시저장 사용자별 분리가 필요하면 설계 재검토
