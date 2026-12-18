# SoundCraft 음악 자료 조사·분석·장비 등록 고도화 계획

> 작성일: 2026-12-18
> 상태: 조사 및 설계 문서. 코드, DB, 유료 API는 변경하지 않음.
> 기준: 실제 코드를 우선한다. `PROJECT_HANDOFF.md`와 충돌하면 6장에서 정리한다.

---

## 1. 사용자 결정 사항

| # | 항목 | 결정 | 처리 |
| :-: | :--- | :--- | :--- |
| 1 | AI 호출 방식 | pickle API를 호출할 수 있도록 연결 | 엔드포인트, 인증 방식, 모델명, 검색 도구 지원 여부를 받은 뒤 확정 (3.3 참고) |
| 2 | Discogs 개인 토큰 | 하지 않음 | 제외 |
| 3 | Reddit OAuth 앱 | 하지 않음 | 제외 |
| 4 | 원칙 6 변경 | 허용. 추정값은 `estimated` 표시와 근거를 붙여 사용 | 구현 단계에서 `PROJECT_HANDOFF.md` 1번과 `sound_recipes.py` 주석 반영 |
| 5 | 사이트 문구 교체 | 허용. "5대" 문구를 "음악 분석"으로 교체 | 백업 후 마이그레이션 (7장) |
| 6 | 6단계 마감, 보안 이슈 | 1, 4, 5 처리 후 승인 | 대기 |

---

## 2. 현재 구조와 문제점

### 2.1 현재 구조 (코드 확인)

| 영역 | 파일 | 현재 상태 |
| :--- | :--- | :--- |
| 수집 | `app/core/collector.py` | MusicBrainz 녹음 검색, 영문 Wikipedia 인포박스와 절 발췌. 다국어, 웹 검색, 재시도 없음 |
| 분석 | `app/core/analyzer.py` | 프롬프트에 "5대 분석 영역" 하드코딩. 장르 if문으로 `key_sounds` 생성 |
| 모델 | `app/core/models.py` | 5개 고정 클래스 (Harmony, Rhythm, Instruments, Sound, Production) |
| 사운드 템플릿 | `app/core/sound_recipes.py` | 고정 5종 x 장비 3종 = 15칸, 전부 `unset` |
| 레시피 | `app/core/gear_mapper.py` | Fuzz 레시피 3종 하드코딩 |
| 장비 허용 목록 | `app/core/gear_whitelist.py` | 장비 3종 정적 dict |
| AI 추천 | `app/core/recipe_generator.py`, `recipe_validator.py` | 프로바이더 3종, 검증 통과 값만 채택. API는 공식 자료(`facts`)를 `None`으로 전달 |
| 노브 범위 | `app/v2/ranges.py` | 장비 3종 고정 |
| 라이브러리 | `app/api/library.py`, `app/db/repository.py` | `VALID_GEARS` 3종 고정, 인증 없음 |
| v2 API | `app/v2/api.py` | 장비 목록이 여러 곳에 중복 |
| 엑셀 | `app/core/excel_exporter.py` | 시트명 "5대 음악 분석 (Music Analysis)" 하드코딩 |
| 사이트 문구 | `app/v2/store.py` DEFAULT_CONFIG, DB `v2_site_config` | `search.subtitle`에 "5대 차원" 문구. DB published, draft 모두 포함 |

### 2.2 DB 현황 (읽기 전용 조회)

- `tracks` 0건, `saved_recipes` 0건, `param_overrides` 0건
- `v2_users` 0명, `v2_analyses` 0건, `v2_site_history` 0건
- `v2_site_config` 1행 (published, draft 모두 "5대" 문구 포함)

사용자 데이터가 없어 호환 부담은 낮다. 그래도 구현 전 `data/soundcraft.db`를 백업한다.

### 2.3 문제점

1. 자료가 얇다. MusicBrainz 태그와 영문 Wikipedia 인포박스 중심. 샘플 8곡에서 MusicBrainz 연주자 관계는 0건이었고, Wikipedia "Personnel" 절이 가장 유용했다.
2. 분석 축이 고정되어 있다. "5대" 구조가 코드, 모델, 엑셀, 문구에 퍼져 있다.
3. 사운드가 곡 자료와 무관하다. 장르 if문과 고정 템플릿 15칸이 모두 미지정이다.
4. 장비 목록이 코드에 고정되어 있다. 사용자 장비 등록 경로가 없다.
5. 사실과 추정 구분이 약하다. 규칙 기반 폴백이 `is_verified: True`를 쓰는데, 실제 크레딧 확인 없이 표시된다.
6. 라이브러리 API에 인증이 없다. 사용자별 장비 등록 전에 반드시 해결해야 한다.
7. AI 프롬프트가 사운드 ID를 제한하지 않아 출력마다 ID가 달라질 수 있다.

---

## 3. 자료 수집 방식 비교

정확성과 속도는 공식 문서와 코드 기준의 정성 판단이다. 실측은 승인 후 소규모 테스트로 확인한다.

| 방식 | 출처 표기 | 깊이 | 속도 | 비용 (공식 문서 기준) | 비고 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Gemini Google Search 그라운딩 | url_citation 포함 | 중상 | 중 | 월 5,000건 무료, 이후 $14 / 1,000건 (실행된 고유 쿼리 기준) | 기존 Gemini 키 재사용. 쿼리 수가 가변이라 곡당 비용 변동 |
| OpenAI Web Search (Responses API) | url_citation 포함 | 높음 | 느림 | 도구 비용 + 토큰 비용. 단가 미확인 | 현재 OpenAI 키 없음 |
| Perplexity Search API | 결과 URL, 발췌문 | 중 | 빠름 | $5 / 1,000건 (fast $1), 토큰 과금 없음 | 답변 생성은 별도 LLM 필요 |
| Tavily | 결과 URL | 중 | 빠름 | Basic 1 크레딧, Advanced 2 크레딧, 무료 월 1,000 크레딧 | 음악 특화 기능 미확인 |
| Brave LLM Context | 결과 URL, 수집 시각 | 중상 | 빠름 | $5 / 1,000건, 월 $5 크레딧 포함 | 검색 전용. 답변은 기존 LLM이 담당 |
| MusicBrainz + Wikipedia (현행) | 공식 URL | 낮음~중 | 중 | 무료 | 503, 429 빈번. 유지 |

### 3.1 권장

- **기본 경로:** 기존 MusicBrainz, Wikipedia 수집기를 유지하고 그 위에 검색 계층을 추가한다.
- **검색 계층:** pickle API가 웹 검색 도구를 지원하면 우선 사용한다. 지원하지 않거나 연결 정보를 받지 못하면 Gemini Google Search 그라운딩을 다음 후보로 쓴다 (`.env`에 Gemini 키가 이미 있음).
- **보류:** Perplexity는 답변형 API와 기능이 겹치므로 검색 전용으로 쓸 때만 재검토. Tavily, Brave는 대안.
- **근거 등급:** 모든 자료는 출처 URL과 함께 저장하고 `[FACT]`, `[INFERRED]`, `[UNVERIFIED]`로 구분한다. 웹 검색 결과는 기본 `[UNVERIFIED]`이며, 여러 출처에서 확인될 때만 `[FACT]`로 승격한다.

### 3.2 검색 쿼리 전략

- 곡명과 아티스트를 원어와 영문으로 각각 검색한다. 한국어 곡이면 한국어 검색을 추가한다.
- 주제 순서: 인터뷰, 프로듀서 노트, 장비, 악보, 크레딧, 이펙트.
- 쿼리 수와 결과 수에 상한을 두어 곡당 비용을 제한한다.

### 3.3 pickle API 연결 전 확인 사항

프로젝트 코드에 `pickle` 문자열은 없다. 실행 환경의 모델 표기(`pickle/anthropic/claude-haiku-5.5`)로 보아 게이트웨이 형태로 보이나 추측하지 않는다. 다음 정보를 받은 뒤 확정한다.

1. 기본 URL과 호환 방식 (OpenAI 호환 여부)
2. 인증 키 환경변수 이름
3. 사용할 모델 목록
4. 웹 검색 도구 지원 여부와 호출 형식
5. 과금 단위

---

## 4. 새 음악 분석 구조

### 4.1 명칭

- 사용자 화면: "음악 분석". "5대 음악 분석"은 사용하지 않는다.

### 4.2 기본 영역 (6개)

1. 선율 (Melody)
2. 화성 (Harmony)
3. 리듬 (Rhythm)
4. 곡의 구성 (Song Structure / Form)
5. 악기 및 편곡 (Instrumentation & Arrangement)
6. 사운드 (Sound & Production) - 기존 프로덕션 항목 통합

기본 영역은 출발점이다. 곡 특성과 질문에 따라 항목을 추가하거나 세분화할 수 있어야 한다.

### 4.3 데이터 구조

고정 필드 대신 동적 섹션 목록을 쓴다.

```
analysis
  track, artist, release_year, genre
  schema_version: 2
  sections: [
    { key: "melody", title: "선율",
      items: [ { label, content, status: FACT|INFERRED|UNVERIFIED,
                 sources: [{title, url, retrieved_at}], confidence } ] }
  ]
  key_sounds: [ ... ]   # 6장
```

- `schema_version` 없음 = v1로 본다.
- 조회 시 v1은 기존 필드를 읽어 v2 형태로 변환해 보여준다. 기존 JSON은 덮어쓰지 않는다.

### 4.4 변경 파일

| 파일 | 변경 내용 |
| :--- | :--- |
| `app/core/models.py` | 고정 클래스를 동적 섹션 모델로 교체, v1 읽기 호환 유지 |
| `app/core/analyzer.py` | 프롬프트의 "5대" 문구 제거, 6개 영역과 확장 지시. 장르 if문 제거 |
| `app/core/excel_exporter.py` | 시트명 "음악 분석", 섹션을 행으로 펼침 |
| `app/db/repository.py` | `analysis_json`에 schema_version 저장 |
| `app/static_v2/assets/*.js`, `*.html` | 섹션 렌더링으로 교체 (v1은 변환 후 표시) |

---

## 5. 사용자 장비 등록 구조

### 5.1 목표

- 사용자가 DAW, 가상악기, 플러그인, 하드웨어를 직접 등록한다.
- AI가 제조사, 모델, 버전을 식별하고 공식 매뉴얼을 조사해 파라미터를 확인한다.
- 확인된 정보를 저장하고 재사용한다.
- 기존 3종(Guitar Rig 7 Player, Ableton Live 12 Lite, Kurzweil PC3)은 검증용 시드 데이터로 유지한다.

### 5.2 데이터 모델 (신규 테이블)

| 테이블 | 역할 |
| :--- | :--- |
| `gear_profiles` | 장비 기본 정보 (소유자 user_id 또는 공용, 제조사, 모델, 버전, 종류, 상태) |
| `gear_modules` | 장비 내 모듈 (이펙트, 앰프 등) |
| `gear_params` | 파라미터 (이름, 단위, 최소, 최대, 열거값, 근거 등급, 근거 URL) |
| `gear_sources` | 조사 출처 (매뉴얼 URL, 확인 시각) |

- 기존 3종은 `source = "seed_verified"`로 이관한다.
- `gear_whitelist.WHITELIST` 구조는 어댑터로 유지해 `recipe_validator.py` 호출부를 바꾸지 않는다.

### 5.3 등록 흐름

1. 사용자가 장비 이름을 입력한다 (예: "Neural DSP Archetype Gojira").
2. AI가 제조사, 모델, 버전 후보를 제시하고 사용자가 확인한다.
3. 공식 자료를 조사해 모듈과 파라미터 목록을 만든다.
4. 각 파라미터에 근거 등급을 붙인다.
   - 공식 매뉴얼 확인: `verified` (출처 URL 필수)
   - 자료에서 추정: `estimated` (근거 문장 필수)
   - 확인 불가: 목록에 넣지 않는다
5. 사용자가 최종 확인하고 저장한다.

### 5.4 검증 규칙

- 저장된 장비 목록에 있는 모듈과 파라미터만 레시피에 쓸 수 있다 (현행 검증기 원칙 유지).
- 범위가 없는 파라미터는 `estimated`로 표시한다.
- 사용자 장비는 소유자에게만 보인다 (인증 이슈 해결 후 적용).
- 매뉴얼을 찾지 못한 장비는 "미검증"으로 저장하고, 생성 결과에 불확실성을 표시한다.

---

## 6. 곡별 대표 사운드 추출과 레시피 연계

### 6.1 목표 흐름

음악 검색 → 자료 조사 → 음악 분석 → 대표 사운드 추출 → 사용자 장비 선택 → AI 구현 레시피 생성 → 피드백, 저장

### 6.2 대표 사운드 추출

- 입력: 곡별 수집 자료 (조사 결과와 분석의 악기 항목)
- 출력: 곡마다 달라지는 `key_sounds`
- 항목 스키마: `{sound_name, instrument, role, evidence_source, evidence_level, language}`
- 근거가 없는 사운드는 만들지 않는다. 자료가 부족하면 빈 목록과 안내를 반환한다.
- 고정 `SOUND_TEMPLATES`는 삭제하지 않고 예시로 보관하거나 곡 분석과 연결한다 (단계 5에서 결정).

### 6.3 레시피 생성

- 기존 `recipe_generator.py`와 `recipe_validator.py`를 재사용한다.
- 프롬프트에 `key_sounds`의 근거를 넣는다.
- 결과는 항상 `ai_suggestion`이며 원곡 설정이 아님을 명시한다.
- 검증기를 통과한 값만 저장한다.
- 추정값은 `estimated`와 근거를 함께 표시한다 (원칙 6 변경 반영).

### 6.4 자료가 부족한 경우

- 사용자가 목표 사운드를 직접 설명해 레시피를 생성할 수 있어야 한다. 현재 `POST /api/v2/recipe/generate`가 이 경로를 이미 지원한다.
- 곡 자료가 없으면 "자료 부족" 안내를 보여준다.

---

## 7. 사이트 문구 마이그레이션

- 대상: `v2_site_config`의 `published_json`, `draft_json` 안의 `texts.search.subtitle`
- 방법: 백업 생성 후 문구만 교체. `v2_site_history`에 이력 기록.
- 코드 기본값 `DEFAULT_CONFIG`도 함께 바꾼다.
- 검색 화면 문구와 엑셀 시트명도 같은 단계에서 바꾼다.
- 기존 테스트(`texts.*` 키가 `DEFAULT_CONFIG`에 있는지 확인)를 통과해야 한다.

---

## 8. 보안 및 기존 기능 보호

- `/api/library/*`에 로그인 인증을 추가한다 (사용자 장비 등록 전 필수).
- `/api/search`는 유료 AI 호출이 있으므로 로그인 필요를 권장한다. 결정 필요.
- DB 삭제, 초기화, Git 강제 복원은 하지 않는다. 스키마 변경은 추가 방식(신규 테이블, ALTER)만 쓴다.
- v2 UI와 기존 정상 기능은 유지한다.

---

## 9. 수정 대상 파일 요약

| 구분 | 파일 | 단계 |
| :--- | :--- | :-: |
| 보안 | `app/api/library.py`, `app/v2/api.py` | 1 |
| 자료 수집 | `app/core/collector.py` 확장, 신규 `app/core/web_search.py` | 2 |
| 분석 | `app/core/analyzer.py`, `app/core/models.py`, `app/core/excel_exporter.py`, `app/db/repository.py` | 3 |
| 장비 | 신규 `app/core/gear_registry.py`, `app/db/*`, `app/core/gear_whitelist.py` (어댑터) | 4 |
| 사운드 | `app/core/sound_recipes.py`, `app/api/search.py` | 5 |
| 레시피 | `app/core/recipe_generator.py`, `app/core/recipe_validator.py` | 5 |
| 화면 | `app/static_v2/assets/search.js`, `studio.js`, `ai_recipe.js`, `app/v2/store.py` | 3-6 |
| 문서 | `PROJECT_HANDOFF.md`, `docs/USER_MANUAL.md`, `README.md` | 7 |

---

## 10. 단계별 개발 계획

각 단계마다 테스트와 worklog 기록 후 승인받고 다음으로 넘어간다.

| 단계 | 내용 | 완료 기준 | 상태 |
| :-: | :--- | :--- | :--- |
| 0 | DB 백업, 기존 테스트 재실행 (현 상태 기록) | 테스트 결과 worklog 기록 | 백업 완료, 재실행은 아래 "검증 결과" 참고 |
| 1 | 라이브러리 API 인증 추가 | 비로그인 접근 거부 테스트 통과 | 완료 (`test_library_auth`) |
| 1-1 | 사용자별 데이터 분리 | 타 사용자 404, 소유자 컬럼 마이그레이션 | 완료 (`test_library_owner`) |
| 2 | pickle API 연결과 자료 검색 계층 추가 | 샘플 3곡 출처 기록 확인 (승인 후 유료 호출) | 연결과 60초 타임아웃, 방어 처리 완료. 샘플 3곡 검증은 미실행 |
| 3 | 음악 분석 6개 영역 구조 (v1 읽기 호환) | v1 로드, v2 생성 테스트 | 완료 (`test_analysis_schema` 10개). 새 저장과 검색 응답은 v2, 기존 v1 행은 읽을 때만 변환하고 DB 원본은 유지 |
| 4 | 장비 등록 구조와 AI 장비 조사 | 사용자 장비 1종 등록 후 레시피 생성 | 부분 완료: 테이블 4종, 시드 3종 이관(`test_gear_repo` 8개), 검증기 DB 기준 동작, 등록 API `/api/gears`(`test_gears_api` 12개). AI 조사 `POST /api/gears/research`는 초안만 반환하고 저장하지 않음(`test_gear_research` 15개, LLM mock). 실제 AI 조사 호출은 미실행 (유료 호출 승인 필요). 화면은 미구현 |
| 5 | 곡별 대표 사운드 추출과 레시피 연계 | 곡마다 다른 사운드 목록, 자료 부족 시 안내 | 1차 완료: 장르 템플릿 제거, 자료 악기 언급에서만 사운드 생성(`app/core/key_sounds.py`, `test_key_sounds` 8개). 근거 없으면 빈 목록과 안내. 레시피 연계 고도화는 후속 |
| 6 | 사이트 문구, 엑셀 시트명 교체 | texts 테스트 통과, DB 문구 확인 | 완료: 엑셀 시트명 "음악 분석 (Music Analysis)", 프롬프트·검색 화면·기본 설정 문구 교체. 실DB `v2_site_config`(published, draft)의 `search.subtitle` 교체 완료. 백업 `data/backup_20261218_080926` |
| 8 | 후속 정리: main_cli 문구, 폴백 장르 분기 제거 | 사용자 결정(값 비우기) 반영 | 완료: `main_cli.py` "5대" 2곳 교체. `analyzer.py` 장르 분기 제거, 근거 없는 음악 항목은 빈 content + UNVERIFIED (`test_fallback_no_guess` 3개, `test_analyzer` 기대값 갱신) |
| 7 | 문서 충돌 정리, 원칙 6 반영, 6단계 마감 | PROJECT_HANDOFF 갱신 | 완료: `PROJECT_HANDOFF.md` 1번 원칙 6, `sound_recipes.py` 주석, `USER_MANUAL.md`, `README.md` 반영. 나머지 "5대" 표기는 과거 일지와 계획 문서(이력)라 그대로 둠 |
| 9 | 수집 안정화, 유료 호출 경로 제한 | 무료 검증 | 완료: `collector.py` 재시도(429/502/503/504, 403 미재시도)와 10분 캐시(`test_collector_retry` 7개). `test_analyzer` 고정 픽스처 전환(외부 호출 없음). 장비 파라미터 근거 고정(`test_gear_param_evidence` 5개). 장비 조사는 피클만 허용, 다른 provider 400 거절, 서버 키 경로 피클 고정(`test_gear_research` 17개). 시범·조사 스크립트 provider 고정. 전체 26개 모듈 통과. 샘플 3곡 실호출·검색 실험·장비 AI 자동화는 승인 전 미실행 |

### 검증 결과 (이번 세션)

- 18개 테스트 모듈 전부 통과. 브라우저 UI 테스트 2종은 `/api/search`를 고정 응답으로 바꿔 유료 LLM 호출 없이 실행한다 (`tests/_fake_search.py`).
- 분석 결과 조립 실패(예: pickle 응답에 `harmony` 누락) 시 500 대신 규칙 기반 결과로 대체하도록 수정 (`app/core/analyzer.py` `analyze`, `_build_result`). 단위 테스트 `tests/test_analyzer_fallback.py` 4개.
- `app/api/search.py` 분석 예외를 `logger.exception`으로 기록하도록 수정.
- `app/db/repository.py`는 원본 파일이 없어 재작성했다. 중복 제거, 빈 값 거부, AI 기본값과 같은 값 미저장 로직을 테스트 기대값에 맞춰 복원했다. 원본과 동일한지는 보장할 수 없으므로 리뷰가 필요하다.
- 세션 중 pickle 실호출이 승인 범위(1회)를 넘어 2회 추가 발생했다. 원인 진단 목적이었다.

---

## 11. 문서 충돌 정리 (PROJECT_HANDOFF.md 대비)

| 항목 | PROJECT_HANDOFF.md | 이 계획 | 처리 |
| :--- | :--- | :--- | :--- |
| 원칙 6 (추정값) | 추정으로 채우지 않음 | 허용 (estimated, 근거 표시) | 사용자 승인 반영. 핸드오프 1번과 `sound_recipes.py` 주석 수정 |
| 분석 항목 | 5대 차원 | 음악 분석 6개 영역 | 명칭과 구조 변경 |
| 장비 | 3종 고정 | 사용자 등록 확장 구조, 3종은 시드 | 확장 |
| 사이트 문구 | 기존 "5대" 문구 | "음악 분석" | 백업 후 교체 |
| 검색 API | MusicBrainz, Wikipedia 중심 | 웹 검색 계층 추가 (pickle 또는 Gemini 그라운딩) | 정보 수령 후 확정 |
| 라이브러리 인증 | 보안 이슈로 기록 | 단계 1에서 해결 | 6단계 마감 전 처리 |
| 6단계 상태 | 테스트 미실행 | 단계 0에서 재실행 | 결과 기록 |

---

## 12. 승인 대기 항목

1. pickle API 연결 정보: 연결 완료 (승인 상태 반영).
2. `/api/search` 로그인 필요 여부: 서버 키 경로는 로그인 필요로 구현 완료.
3. 단계 0: 백업 완료, 테스트 재실행 완료.
4. 다음 결정 필요: 단계 2 샘플 3곡 실호출 검증(유료 호출 발생), 단계 3 이후 착수 승인.
