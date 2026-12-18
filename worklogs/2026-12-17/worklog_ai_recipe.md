# AI 레시피 생성 기능 작업 일지 (2026-12-17)

## 1. 방향 (사용자 결정)
- 목표: 사용자가 파라미터를 입력하지 않고, AI가 보유 장비(Guitar Rig 7 Player, Ableton Live 12 Lite, Kurzweil PC3)로 목표 사운드를 구현할 **추천 시작값**을 제안한다.
- 원칙
  - 원곡의 실제 장비·설정은 단정하지 않는다.
  - AI 설정값은 "유사 사운드를 위한 추천 시작값 (원곡 설정 아님)"으로 표시한다.
  - 모든 값은 화이트리스트 검증을 통과해야 표시한다. 실패 시 임의 값을 정상 결과로 내지 않는다.
  - `sound_recipes.py`의 5종 x 3장비 구조는 예제/캐시 용도로만 둔다.

## 2. 설계 승인 및 단계
| 단계 | 내용 | 상태 |
| :--- | :--- | :--- |
| 1 | 화이트리스트(`gear_whitelist.py`), 검증기(`recipe_validator.py`), 단위 테스트 | 완료 |
| 2 | AI 생성기(`recipe_generator.py`), 모킹 테스트 | 대기 |
| 3 | `POST /api/v2/recipe/generate` | 대기 |
| 4 | 스튜디오 UI (생성 버튼, 추천 배지, 거부 항목 표시) | 대기 |
| 5 | E2E, 회귀 검증, 일지 | 대기 |

## 3. 1단계 구현 내용

### 3-1. `app/core/gear_whitelist.py`
- 장비별 모듈, 파라미터, 단위, 범위, enum을 코드 데이터로 정의 (검증의 단일 출처).
- 근거 구분 `source`:
  - `spec`: `docs/GEAR_SPECS.md`에 범위까지 명시된 항목
  - `recipe`: 문서에는 이름만 있고 기존 `gear_mapper.py` 레시피에서 쓰는 파라미터
  - `estimated`: 문서에 범위가 없고 단위 기본 범위를 쓰는 항목 (화면에서 "추정" 표시)
- `INFO_BLOCKS`: PC3 `Program Selection`처럼 모듈이 아닌 설명형 블록. 파라미터 검증 대상이 아니며 info로만 전달.

### 3-2. `app/core/recipe_validator.py`
- `validate_recipe(gear, raw)` → `ValidationResult(status, accepted_chain, rejected, info_blocks, uncertainty, basis)`
- 상태: `ready` (전부 통과), `partial` (일부 거부), `error` (채택 0개).
- 거부 사유: `gear_not_supported`, `no_signal_chain`, `module_not_in_whitelist`, `not_in_whitelist`, `empty`, `not_numeric`, `not_in_enum`, `out_of_range`, `duplicate`.
- 정규화: 모듈명 괄호 설명 제거 (`Jump (JCM800 Amp Head)` → `Jump`), 비율 표기 `3.5:1` 숫자 인식.

### 3-3. 검증 중 발견한 문제와 처리
- 기존 Fuzz 레시피를 검증기에 넣었을 때 **Guitar Rig 12개, Kurzweil 4개 파라미터가 거부됨**. 원인:
  1. 모듈명 괄호 표기 불일치 → 정규화로 해결
  2. Ableton `Compressor Ratio "3.5:1"` 숫자 파싱 실패 → 비율 표기 허용으로 해결
  3. Kurzweil `Program Selection`(설명형) → `INFO_BLOCKS`로 분리
- 수정 후 기존 Guitar Rig, Ableton, Kurzweil 레시피 모두 `ready`, 거부 0.

## 4. 테스트 결과
- `tests/test_recipe_validator.py`: **19/19 통과**
  - 정상 레시피 ready, 없는 모듈/파라미터, 빈 값, 숫자 아님, 범위 초과, enum 불일치, 중복, 장비-모듈 불일치, 미지원 장비, 체인 없음, uncertainty/basis 전달
  - Saturator Drive 36dB 경계, 괄호 정규화, Ratio 표기, info 블록 분리, 기존 레시피 3종 회귀, 화이트리스트 형식 검사

## 5. 한계 및 주의
- 화이트리스트에 `estimated` 항목(Noise Gate, Compressor 등)은 문서 근거가 없는 추정 범위다. 화면에서 추정 표시가 필요하다.
- 기존 `docs/GEAR_SPECS.md`에 있는 `Solid EQ`, `Delay Man`, `Chorus/Flanger`, `Auto Filter`의 세부 항목 중 일부는 화이트리스트에 넣지 않았다 (레시피 근거 없음). 필요 시 승인 후 추가.
- 검증기는 "값이 허용 범위인지"만 본다. 음향적으로 적절한지는 검증하지 않는다 (사용자의 장비 시험과 피드백으로 확인).

## 6. 2단계 구현: AI 레시피 생성기

### 6-1. `app/core/recipe_generator.py`
- `RECIPE_SYSTEM_PROMPT`: 원곡 설정 단정 금지, 허용 목록 외 이름 금지, 근거 부족은 `uncertainty`에 기록, JSON만 출력.
- `build_prompt(gear, description, facts)`: 장비 이름, 사용자 설명, 공식 자료(없으면 "없음" 명시), 허용 모듈 요약, 설명형 블록 목록을 묶음.
- `_call_provider(provider, api_key, prompt, timeout)`: gemini, openai, anthropic 세 프로바이더 호출. 실패는 `GenerationError(code, message)`로 올림.
  - 실패 코드: `no_api_key`, `timeout`, `network`, `auth`(401/403), `rate_limit`(429), `http_error`, `bad_response`, `unsupported_provider`, `invalid_json`.
  - `analyzer.py`의 `_call_*`는 예외를 삼켜 사유가 없으므로 재사용하지 않고 같은 엔드포인트/설정(`app.config.settings`)만 공유. 기존 분석 동작은 변경 없음.
- `RecipeGenerator.generate(gear, description, facts, _call=None)`: 호출 → JSON 추출 → `validate_recipe` → 상태 결정.
  - 검증 통과 0개 → `status=error`, `recipe=None`, `error.code=no_valid_parameters`.
  - 일부 거부 → `status=partial`, 레시피는 채택 항목만, 안내는 `notice` (실패 아님).
  - 전부 통과 → `status=ready`.
  - 모든 결과에 `kind="ai_suggestion"`과 `label`("유사 사운드를 위한 추천 시작값 (원곡에서 실제로 쓰인 설정이 아닙니다)") 포함.

### 6-2. 테스트 `tests/test_recipe_generator.py`: 24/24 통과
- 프롬프트: 허용 목록 포함, 장비 이름 포함, 공식 자료 없음 명시
- JSON 추출: 순수 JSON, 문장 속 JSON, 잘못된 응답, 객체 아님
- 상태: ready, partial(notice, error 아님), 전부 무효(error, 레시피 없음), 미지원 장비, 빈 설명
- 실패 경로(임의 값 미생성 확인): 키 없음, 타임아웃, 잘못된 JSON, HTTP 401/429/500, 네트워크 예외, 타임아웃 예외, 응답 형식 오류, 미지원 프로바이더
- 프로바이더 요청 형식: gemini, openai, anthropic 엔드포인트와 타임아웃 25초 확인 (모킹)

### 6-3. 회귀 테스트
- 전체 106개 통과: `test_v2`, `test_v2_parity`, `test_analyzer`, `test_gear_mapper`, `test_library`, `test_error_handling`, `test_recipe_validator`, `test_recipe_generator`, `test_ui`, `test_integration`, `test_library_ui`

### 6-4. 한계
- 실제 AI 호출은 자동 테스트에서 하지 않았다. 키가 있을 때 수동 확인이 필요하다.
- 프롬프트 품질(사운드 근사도)은 자동 테스트로 검증할 수 없다. 사용자의 장비 시험과 피드백으로 확인한다.
- 모델명(`gemini-2.0-flash`, `gpt-4o`, `claude-3-5-sonnet-20241022`)은 기존 analyzer 코드를 그대로 따랐다. 현재 지원 여부는 확인하지 못했다.
- `GenerationResult.recipe`는 검증 통과 체인만 담으며, 원곡 설정 정보는 포함하지 않는다.

## 7. 3단계 구현: `POST /api/v2/recipe/generate`

### 7-1. 정책 결정 (기본값, 사용자 확인 필요)
- **인증:** 로그인 필수 (AI 호출 비용 보호). 비로그인 401.
- **입력 제한:** `gear` 최대 20자, `description` 1~1000자 (초과 시 422).
- **공식 자료(facts):** 클라이언트 입력을 받지 않음. 서버가 `facts=None`으로 호출하여 프롬프트 주입을 막음.
- **응답:** `GenerationResult.to_dict()` 그대로. 항상 `kind=ai_suggestion`, 실패도 HTTP 200에 `status=error`와 `error.code`로 전달.

### 7-2. 구현 파일
- `app/v2/api.py`: `RecipeGenerateIn`, `generate_recipe` 엔드포인트 추가
- `tests/test_recipe_api.py`: 7개 테스트 (비로그인 401, 길이 초과 422, 빈 설명 422, 미지원 장비, 성공 시 라벨, 실패 시 recipe 없음, facts 주입 차단). `_call_provider`는 모킹하여 실제 AI 호출 없음.

### 7-3. 회귀 테스트
- 전체 113개 통과 (기존 106개 + 신규 7개)

### 7-4. 한계
- 실제 AI 프로바이더 호출은 여전히 수동 확인이 필요함.
- 엔드포인트에 대한 레이트 리밋은 없음. 로그인 사용자 기준으로만 제한됨.

## 8. 4단계 구현: 스튜디오 UI

### 8-1. 구현 내용
- `app/static_v2/studio.html`: 하단에 "AI 추천 시작값" 카드 추가 (설명 입력 1000자, 카운터, 생성 버튼, 메시지, 결과 영역). `assets/ai_recipe.js` 로드.
- `app/static_v2/assets/ai_recipe.js` (신규):
  - 장비 선택은 기존 `#gear` 값을 공유.
  - 결과는 읽기 전용으로 표시. 기존 노브/저장 흐름(`studio.js`)과 섞지 않음.
  - 항상 `label`("원곡에서 실제로 쓰인 설정이 아닙니다") 표시, `추천 시작값` 배지.
  - `partial`: notice 표시, 제외 항목은 `<details>`로 사유와 함께 표시.
  - `error`: 오류 코드별 한국어 안내. 체인은 표시하지 않음.
  - 추정 범위 항목에 "(추정 범위)" 표기.
- 기존 `studio.js`는 변경하지 않음 (회귀 위험 회피).

### 8-2. 승인 범위와 정책 (사용자 승인)
- 3단계 정책(로그인 필수, 1000자, facts 서버 고정) 그대로 적용.
- 4단계 UI, 5단계 E2E/회귀/일지 승인.

## 8-3. 실제 AI 호출 확인 (2026-12-17, Gemini)

- 결과: **실제 호출 성공.** `ableton` 장비, "따뜻하고 살짝 찌그러진 베이스..." 설명 -> `ready`, 거부 0개, 4개 모듈 채택.
- 발견 및 수정 사항
  1. **모델 404:** 기존 `gemini-2.0-flash`는 현재 신규 사용자에게 제공되지 않음 (API 응답으로 확인).
     - `recipe_generator.py`: `gemini-3.5-flash`로 변경
     - `analyzer.py`(기존 분석 기능)도 같은 404였으므로 `gemini-3.5-flash`로 변경. 기존 `tests/test_analyzer.py` 3개 통과.
  2. **503 과부하:** `gemini-3.5-flash-lite`와 `gemini-flash-latest`에서 503이 반복됨. 과부하 빈도가 낮은 `gemini-3.5-flash`를 선택.
  3. **단위 중복 표시:** AI가 값에 단위를 포함해 보내면(`"4.0 dB"`) 화면이 단위를 한 번 더 붙여 `4.0 dB dB`로 보임.
     - `ai_recipe.js`: 값에 단위 문자열이 이미 있으면 단위를 붙이지 않도록 수정.
     - 검증기 저장 형식은 변경하지 않음.
- 한계
  - 503은 일시적 과부하이므로 실사용 시 재시도 안내가 필요함 (현재 사용자에게 "다시 시도" 메시지 표시됨).
  - 모델 이름은 Google이 자주 바꾸므로 404 발생 시 `ListModels`로 확인 필요.
  - 추천 값의 음향적 적절성은 사용자 청취 확인 필요.

## 9. 5단계: E2E와 회귀

### 9-1. 신규 E2E `tests/test_ai_recipe_ui.py` (포트 8010, 3개)
- ready/partial: AI 추천 라벨, 체인 값, 제외 항목 1개, notice 표시, 요청 본문(gear, description) 확인, 페이지 JS 오류 없음
- error(timeout): 한국어 사유 표시, 체인 미표시
- 빈 설명: 클라이언트에서 차단, 요청 미발생
- 생성 API는 `page.route`로 모킹 (실제 AI 호출 없음)

### 9-2. 회귀
- 전체 116개 통과 (기존 113 + E2E 3)
- 명령: `python -m unittest tests.test_v2 tests.test_v2_parity tests.test_recipe_api tests.test_ai_recipe_ui tests.test_recipe_validator tests.test_recipe_generator tests.test_analyzer tests.test_gear_mapper tests.test_library tests.test_error_handling tests.test_ui tests.test_integration tests.test_library_ui`

### 9-3. 한계
- 실제 AI 프로바이더 호출은 자동 테스트에서 하지 않음. API 키 환경에서 수동 확인 필요.
- 디자인(색감, 레이아웃)은 사람이 직접 확인 필요. 자동 테스트는 텍스트와 동작만 확인.
- 추천 값의 음향적 적절성은 검증하지 않음 (사용자 시험과 피드백으로 확인).
- 추천 결과를 라이브러리에 저장하는 기능은 이번 범위에 없음 (필요 시 별도 승인).
