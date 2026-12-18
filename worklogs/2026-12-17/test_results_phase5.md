# 5단계 테스트 결과 (사용자 편집, 저장, 엑셀 내보내기)

> 작성일: 2026-12-17
> 대상 코드: `app/db/*`, `app/api/library.py`, `app/core/excel_exporter.py`, `app/static/js/app.js`

## 1. 단위 테스트 (`tests/test_library.py`)

실행: `python -m unittest tests.test_library` (임시 DB, `SOUNDCRAFT_DB_PATH` 사용)

| 영역 | 테스트 수 | 결과 |
| :--- | :---: | :---: |
| 저장/조회 왕복, 곡 중복 재사용(대소문자 무시), 레시피 다중 저장 | 4 | 통과 |
| 곡 메모/레시피 갱신(수정값 전체 교체), 삭제 및 CASCADE, 404 처리 | 5 | 통과 |
| 수정값 검증: 없는 파라미터/모듈 거부, 빈 값 거부, AI값 동일 시 미기록, 중복 제거, 실패 시 롤백 | 6 | 통과 |
| 엑셀: 3시트 구성, 곡 개요, 분석 25행, 수정값 표시/강조, 수식 주입 방지 | 4 | 통과 |

**합계: 19/19 통과.** 기존 `test_gear_mapper`, `test_analyzer` 8개도 함께 통과.

## 2. 버그 수정 (테스트 중 발견)

- **`init_db()` 커넥션 미종료**: `with sqlite3.connect(...)`는 커넥션을 닫지 않아 Windows에서 DB 파일 잠금이 남았음. 테스트 정리 단계에서 `PermissionError`(WinError 32) 14건 발생. `try/finally`로 `conn.close()` 명시하도록 수정 후 해결.
- **수식 주입 테스트 보완**: 초기 작성본은 검사 대상 셀이 빈 값이라 항상 통과하는 무효 테스트였음. 악성 문자열(`=HYPERLINK`, `+cmd`, `-1+1`)을 곡명/메모에 넣고 모든 셀의 `data_type != 'f'`를 검사하도록 재작성.

## 3. API 검증 (실서버, `uvicorn` 포트 8011, 임시 DB)

| 요청 | 기대 | 결과 |
| :--- | :--- | :---: |
| `POST /api/library/save` (정상, 수정값 9.9) | 200, track_id/recipe_id 반환 | 200 |
| `POST /api/library/save` (gear=`nope`) | 400 | 400 |
| `POST /api/library/save` (없는 module_order) | 400 | 400 |
| `GET /api/library` | 200, recipe_count 집계 | 200 |
| `PUT /api/library/{id}/memo` | 200 | 200 |
| `PUT /api/library/recipes/{id}` | 200 | 200 |
| `GET /api/library/{id}` 없는 ID | 404 | 404 |
| `GET /api/library/export.xlsx` | 200, xlsx | 200 (10,287 bytes) |

## 4. 재시작 보존 검증

서버 프로세스 종료 후 재기동하여 `GET /api/library/1` 확인:
- 곡 메모 `hello` 보존
- 레시피 수, 레시피 메모(`m2`) 보존
- 사용자 수정값 `9.9` 보존

## 5. 엑셀 구조 검증

- 시트 3개 정상 생성 (곡 개요 2x8, 5대 분석 16x9, 사운드 레시피 17x13)
- 레시피 시트 헤더 13개 정상
- 수정 행 검출: `Threshold`, AI 추천값 `-48` → 사용자 수정값 `9.9`, 수정 여부 `수정됨`

## 6. E2E 테스트 (`tests/test_library_ui.py`)

실행: `python -m unittest tests.test_library_ui` (Chrome 채널, 포트 8002, 임시 DB)

시나리오: 분석 -> 대표 사운드 선택 -> 노브 `Drive` 값 9.9 적용 -> 사운드 메모 입력 후 저장 -> 저장 목록 열기 -> 수정값(`td.changed`) 표시 확인 -> 곡 메모 수정 -> 스크린샷 -> 전체 엑셀 다운로드 후 `수정됨` 행 확인

**결과: 1/1 통과 (17.9초).** 스크린샷: `tests/library_ui_screenshot.png`

검색 단계는 외부 API(MusicBrainz/Wikipedia)에 의존하므로 네트워크가 없으면 실패할 수 있습니다.

## 7. 미완료 항목

- 알려진 주의점(인수인계 문서 2장) 중 미결정 사항:
  1. 원클릭 피드백으로 바뀐 값은 저장되지 않음 (정책 결정 필요)
  2. 수정값 노브 각도 미갱신
  3. 장비 전환 시 수정값 초기화
