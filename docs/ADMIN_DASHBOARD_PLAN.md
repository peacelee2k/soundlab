# SoundCraft 관리자 대시보드 설계

> 작성일: 2026-12-17
> 상태: **설계 문서.** 구현하지 않았습니다. 승인 후 구현합니다.
> 시제품: `prototype/admin.html` (로그인, 저장, 게시는 동작하지 않음)

---

## 1. 목적

관리자가 **코드를 수정하지 않고** 홈페이지의 콘텐츠, 메뉴, 디자인, 화면 구성을 편집하고, 미리보기로 확인한 뒤 게시하거나 이전 버전으로 되돌릴 수 있어야 합니다.

## 2. 원칙

1. **음악 분석 로직과 분리:** 관리자 기능은 `app/admin/` 별도 모듈로 구현합니다. `app/core/` (분석, 매퍼, 엑셀)과 `app/api/search.py`, `recipe.py`, `library.py`는 수정하지 않습니다.
2. **DB 분리:** 기존 테이블(`tracks`, `saved_recipes`, `param_overrides`)은 건드리지 않습니다. 관리자 데이터는 `admin_` 접두사의 신규 테이블에만 저장합니다.
3. **안전한 기본값:** 관리자 기능은 기본 비활성 상태에서 시작하며, 최초 관리자 계정은 설정 명령으로 생성합니다. 기본 비밀번호를 두지 않습니다.
4. **게시와 임시 저장 분리:** 편집은 임시 저장본에 쌓이고, 게시 시에만 공개 버전이 바뀝니다.
5. **감사 기록:** 모든 게시와 복원은 이력으로 남깁니다.

## 3. 아키텍처

```
[관리자 브라우저]
   │  /admin (로그인 필요)
   ▼
[FastAPI]
   ├─ /api/admin/auth/*      로그인, 로그아웃, 세션 확인
   ├─ /api/admin/content/*   임시 저장 편집, 조회
   ├─ /api/admin/publish     게시, 복원
   ├─ /api/admin/history     버전 이력
   └─ /api/site/public       공개 홈페이지 설정 (인증 없음, 읽기 전용)
   │
   ▼
[SQLite: data/soundcraft.db]  ← 신규 admin_* 테이블만 추가
```

- 공개 홈페이지는 `/api/site/public`으로 **게시된 설정만** 읽어 렌더링합니다.
- 편집기는 임시 저장본을 미리보기 iframe(또는 같은 페이지 내 렌더)에 반영합니다.
- 공개 페이지가 설정을 읽지 못하면 기존 정적 HTML의 기본 문구로 동작합니다 (기능 저하 없음).

## 4. 인증

### 4.0 사용자 계정과 관리자 계정 분리 (추천안)

사용자(일반 회원)는 이메일 가입으로 자기 계정에 레퍼런스와 레시피를 저장합니다. 관리자는 **같은 로그인 체계를 쓰지 않고 별도 경로로 분리**하는 것을 추천합니다.

| 구분 | 일반 사용자 | 관리자 |
| :--- | :--- | :--- |
| 생성 방식 | 이메일 가입 (이메일 인증) | CLI로만 생성 (가입 화면 없음) |
| 테이블 | `users` (신규) | `admin_users` (신규, 4절 참고) |
| 로그인 경로 | `/api/auth/*`, 메인 화면 | `/api/admin/auth/*`, `/admin` |
| 권한 | 본인 데이터만 접근 | 사이트 설정 편집, 게시, 이력 |
| 세션 | 일반 세션 쿠키 | 별도 쿠키 이름, 더 짧은 만료 |
| 2단계 인증 | 선택 사항 | **권장 (TOTP)** |

**이렇게 나누는 이유**
- 관리자 권한이 일반 회원 테이블에 붙으면, 회원 기능의 취약점이 곧 관리자 권한 탈취로 이어집니다.
- 관리자 계정이 가입 화면에 노출되면 공격 표면이 커집니다. CLI 전용 생성이 가장 단순하고 안전합니다.
- 관리자가 일반 사용자의 데이터를 볼 필요가 없으므로, 관리자 권한은 사이트 콘텐츠에만 한정합니다. 회원 데이터 열람 기능은 두지 않습니다.

### 4.1 사용자 회원 가입 (신규)

| 항목 | 설계 |
| :--- | :--- |
| 가입 | 이메일 + 비밀번호 + 표시 이름 |
| 이메일 인증 | 인증 메일 링크 (토큰 해시 저장, 만료 24시간). 로컬 실행 환경에서는 SMTP 설정이 필요하므로 **결정 사항 참고** |
| 비밀번호 | scrypt 해시. 최소 길이 10자, 이메일과 동일 금지 |
| 소유권 | `tracks`, `saved_recipes`에 `user_id` 컬럼 추가가 필요. 기존 데이터는 `user_id = NULL`(공용/미소유)로 마이그레이션 |
| 기존 데이터 | 기존 `data/soundcraft.db`의 곡과 사운드는 보존. 로그인 전 저장 데이터는 "이전 공용 데이터"로 분류하고, 첫 관리자 계정이 확인 후 특정 사용자에게 귀속하는 도구를 제공 |

> 주의: 소유권 컬럼 추가는 **기존 테이블 변경**입니다. 기존 `tracks`의 UNIQUE 규칙(제목+아티스트)은 사용자별로 바뀌어야 하므로, 사용자가 같은 곡을 각자 저장할 수 있도록 복합 키로 재설계가 필요합니다. 이 부분은 R4 단계 전에 별도 마이그레이션 계획으로 승인받습니다.

### 4.2 관리자 계정 (CLI 생성 방식)

| 항목 | 설계 |
| :--- | :--- |
| 계정 생성 | CLI 명령 `python -m app.admin.cli create-admin` (이메일, 비밀번호 입력) |
| 비밀번호 저장 | `argon2-cffi` 또는 표준 라이브러리 `hashlib.scrypt` (추가 의존성 최소화를 위해 scrypt 우선). 평문 저장 금지 |
| 세션 | 서버 측 세션 테이블 `admin_sessions` (토큰 해시, 만료 시각). 쿠키는 `HttpOnly`, `SameSite=Strict` |
| 만료 | 유휴 30분, 절대 12시간 |
| 로그인 시도 제한 | 실패 5회 시 15분 잠금 |
| 로그아웃 | 세션 행 삭제 + 쿠키 만료 |
| 권한 | 관리자 API 전체에 세션 검증 의존성 적용. 인증 없으면 401 |
| CSRF | 상태 변경 요청에 CSRF 토큰 (더블 서브밋) |
| 로컬 한계 | 현재 앱은 `127.0.0.1` 바인딩 기준. 외부 노출 시 HTTPS 필수 (별도 결정 필요) |

## 5. 데이터 모델 (신규 테이블)

```sql
CREATE TABLE IF NOT EXISTS admin_users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS admin_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES admin_users(id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);

-- 사이트 설정 문서 (draft / published 를 한 테이블로, 상태 컬럼으로 구분)
CREATE TABLE IF NOT EXISTS admin_site_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  status TEXT NOT NULL CHECK (status IN ('draft', 'published', 'archived')),
  config_json TEXT NOT NULL,          -- 콘텐츠, 디자인, 메뉴, 섹션 전체
  note TEXT NOT NULL DEFAULT '',      -- 게시 메모
  created_by INTEGER REFERENCES admin_users(id),
  created_at TEXT NOT NULL,
  published_at TEXT
);

CREATE TABLE IF NOT EXISTS admin_audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER REFERENCES admin_users(id),
  action TEXT NOT NULL,               -- login, logout, save_draft, publish, restore
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
```

**버전 관리 방식:**
- `draft`는 행 하나 (편집 중 임시본)
- 게시 시: 기존 `published` → `archived`, `draft` 내용을 새 `published` 행으로 복사
- 복원 시: 선택한 `archived` 행을 새 `draft`로 복사 후 검토, 게시 시 반영
- 이력은 `archived` 행으로 유지 (삭제하지 않음)

## 6. 설정 문서 구조 (`config_json`)

```json
{
  "schema_version": 1,
  "brand": { "name": "SoundCraft", "logo_text": "SC" },
  "menu": [
    { "id": "search", "label": "AI 음악 검색", "label_en": "AI Music Search", "href": "/search", "visible": true, "order": 1, "children": [] },
    { "id": "ideas", "label": "AI 아이디어", "href": "/ideas", "visible": true, "order": 2, "children": [] }
  ],
  "theme": {
    "accent": "#5b5bd6",
    "bg": "#f6f7fb",
    "surface": "#ffffff",
    "text": "#1c1f2a",
    "font_family": "Pretendard, Malgun Gothic, system-ui, sans-serif",
    "card_radius_px": 16,
    "button_radius_px": 10,
    "section_gap_px": 16,
    "density": "comfortable"
  },
  "sections": [
    { "id": "hero", "type": "hero", "visible": true, "order": 1,
      "props": { "title": "무엇을 만들어 볼까요?", "subtitle": "...", "search_placeholder": "...", "cta_label": "검색 시작" } },
    { "id": "workflow", "type": "card_grid", "visible": true, "order": 2,
      "props": { "columns": 4, "cards": [ { "title": "음악 검색", "body": "..." } ] } },
    { "id": "banner", "type": "banner", "visible": false, "order": 3,
      "props": { "text": "", "link": "" } }
  ],
  "board": { "enabled": false, "title": "공지사항", "max_items": 5 }
}
```

**허용된 블록 타입 (미리 정의, 사용자 임의 HTML 금지):**

| 타입 | 편집 가능 속성 |
| :--- | :--- |
| `hero` | 제목, 설명, 검색창 문구, 버튼 문구 |
| `card_grid` | 열 수 (2~4), 카드 제목/본문 목록 |
| `banner` | 문구, 링크, 배경색 |
| `text` | 제목, 본문 (plain text, 마크다운 미사용) |
| `image` | 이미지 경로 (업로드 허용 형식 제한), 대체 텍스트 |
| `board` | 제목, 표시 개수, 활성 여부 |
| `button_row` | 버튼 문구, 링크, 스타일 (primary, secondary) |

> 보안: 본문은 **plain text로만 렌더링** (HTML 이스케이프). 링크는 `http(s)://` 또는 사이트 내부 경로만 허용. `javascript:` 스킴 거부.

## 7. 편집 기능 범위

### 7.1 콘텐츠
- 제목, 설명, 검색창 문구, 버튼 문구, 카드 제목·본문, 배너 문구
- 이미지: 업로드 (png, jpg, webp, 최대 2MB, 파일명 무작위화, 저장 경로는 `app/static/uploads/`로 제한)
- 게시판: 항목 목록 (제목, 본문, 게시일, 표시 여부). 별도 테이블 `admin_board_posts`로 설계 (승인 후 확정)

### 7.2 메뉴
- 이름, 순서 (위/아래 이동), 표시 여부, 하위 메뉴 (최대 2단계)
- 링크는 허용된 내부 경로 목록에서 선택 (임의 URL 입력은 http(s)만 허용)

### 7.3 디자인
- 색상: 강조, 배경, 표면, 텍스트 (WCAG 대비 4.5:1 미달 시 경고 표시, 저장은 허용)
- 글꼴: 허용된 목록에서 선택 (임의 웹폰트 URL 금지)
- 카드 모서리, 버튼 모서리, 섹션 간격
- 버튼 스타일: primary / secondary / outline
- 밀도: comfortable / compact

### 7.4 화면 구성
- 섹션 순서 변경(위/아래 또는 드래그), 표시 토글
- 블록 추가 (허용 목록에서 선택), 삭제 (확인 대화상자)
- 블록별 속성 편집 (7절 표 참고)

## 8. 실시간 미리보기 동작

1. 관리자가 미리보기의 요소를 클릭하면 해당 블록이 선택되고 편집 패널에 속성이 열림
2. 패널 값 변경 시 **클라이언트에서 즉시** 미리보기 DOM 갱신 (서버 왕복 없음)
3. 일정 시간(예: 800ms) 후 자동으로 임시 저장 API 호출 (디바운스)
4. 상단 상태: "변경 사항 있음 / 임시 저장됨 / 게시됨 vN"
5. 버튼: **변경 취소** (마지막 게시본으로 되돌림), **임시 저장**, **게시**
6. 게시 전 검증: 필수 값 누락, 대비 경고, 허용되지 않은 링크 → 게시 차단

## 9. API 명세 (초안)

| 메서드 | 경로 | 인증 | 설명 |
| :--- | :--- | :---: | :--- |
| POST | `/api/admin/auth/login` | 불필요 | 로그인, 쿠키 발급 |
| POST | `/api/admin/auth/logout` | 필요 | 세션 종료 |
| GET | `/api/admin/auth/me` | 필요 | 세션 확인 |
| GET | `/api/admin/draft` | 필요 | 임시 저장본 조회 |
| PUT | `/api/admin/draft` | 필요 | 임시 저장본 갱신 (CSRF 필요) |
| POST | `/api/admin/publish` | 필요 | draft를 게시 (메모 포함) |
| POST | `/api/admin/discard` | 필요 | draft를 마지막 게시본으로 되돌림 |
| GET | `/api/admin/history` | 필요 | 게시 이력 목록 |
| POST | `/api/admin/history/{id}/restore` | 필요 | 이전 버전을 draft로 복사 |
| POST | `/api/admin/uploads` | 필요 | 이미지 업로드 |
| GET | `/api/site/public` | 불필요 | 게시본 설정 (읽기 전용) |

모든 관리자 API는 Pydantic 모델로 입력을 검증하고, 허용되지 않은 필드는 거부합니다 (`extra = "forbid"`).

## 10. 게시, 복원 흐름

```
편집 → 임시 저장(draft) → [검증] → 게시(published 교체, 이전본 archived)
                                   ↘ 실패 시 게시 차단, 사유 표시
이력 목록 → 특정 버전 선택 → draft로 복사 → 미리보기 확인 → 게시
```

- 게시본은 항상 1개만 존재
- 복원도 "복사 후 게시" 방식이므로, 복원 자체가 즉시 공개되지 않음
- 모든 게시·복원은 `admin_audit_log`에 기록

## 11. 기존 기능과의 관계

| 항목 | 영향 |
| :--- | :--- |
| 음악 분석 (`search.py`, `analyzer.py`, `collector.py`) | 없음 |
| 장비 레시피 (`recipe.py`, `gear_mapper.py`) | 없음 |
| 라이브러리 (`library.py`, `repository.py`) | 없음 (기존 테이블 미변경) |
| 엑셀 내보내기 | 없음 |
| 기존 `/` 홈 화면 | 공개 설정 API로 교체 여부는 승인 후 결정. 교체 전까지 기존 문구 유지 |
| DB 파일 | `admin_*` 신규 테이블 추가만 발생. 마이그레이션은 `CREATE TABLE IF NOT EXISTS`로 멱등 처리 |
| 테스트 | 기존 테스트 수정 없음. 관리자 테스트는 `tests/test_admin_*.py`로 추가 |

## 12. 테스트 계획

| 구분 | 항목 |
| :--- | :--- |
| 단위 | 비밀번호 해시 검증, 잘못된 비밀번호 거부, 세션 만료, 로그인 잠금 |
| 단위 | 설정 스키마 검증: 허용되지 않은 블록 타입, `javascript:` 링크, 알 수 없는 필드 거부 |
| 단위 | 게시·복원 시 버전 상태 전이 (draft→published, published→archived) |
| API | 인증 없이 관리자 API 호출 시 401, CSRF 누락 시 403 |
| API | 공개 API가 draft 내용을 노출하지 않는지 확인 |
| 보안 | 업로드 파일 형식 위장(확장자만 바꾼 파일) 거부, 경로 탐색(`../`) 차단 |
| E2E (브라우저) | 로그인 → 제목 수정 → 미리보기 반영 → 게시 → 공개 페이지 반영 → 이력 복원 |
| 회귀 | 기존 `test_library`, `test_gear_mapper`, `test_analyzer`, `test_library_ui`, `test_ui`, `test_error_handling` 통과 유지 |
| 데이터 보호 | 테스트는 임시 DB(`SOUNDCRAFT_DB_PATH`)로 실행. 실제 `data/soundcraft.db` 변경 금지 |

## 13. 구현 단계 (관리자)

| 순서 | 작업 | 완료 기준 |
| :-: | :--- | :--- |
| A1 | 신규 테이블 생성 (멱등), CLI로 관리자 계정 생성 | 기존 DB에서 실행해도 기존 데이터 불변 확인 |
| A2 | 인증 API, 세션, 로그인 잠금 | 단위 테스트 통과, 401/403 검증 |
| A3 | 설정 스키마, 검증기, draft/publish/history API | 단위 테스트 통과 |
| A4 | 관리자 UI (`/admin`), 편집 패널, 실시간 미리보기 | E2E: 수정 → 미리보기 → 게시 |
| A5 | 공개 설정 API 연결, 홈 렌더링 | 게시 전 기존 화면 동일, 게시 후 변경 반영 |
| A6 | 업로드, 게시판, 감사 로그 화면 | 파일 검증 테스트 통과 |

## 14. 승인 전 결정 사항

1. 관리자 계정 생성: **CLI 방식 추천** (4.2절). 최초 실행 시 설정 화면은 공격 표면이 커지므로 비추천
2. 관리자 로그인 2단계 인증(TOTP): 추천 적용 여부
3. 사용자 이메일 인증용 메일 발송 방식 (SMTP 계정 필요 여부 결정)
4. 원격 접속 필요 여부 (현재는 로컬 전용 가정). 외부 공개 시 HTTPS 필수
5. 게시판 기능 포함 여부 (1차 포함 / 2차 이후)
6. 이미지 업로드 허용 용량과 형식 (기본: 2MB, png/jpg/webp)
7. 메뉴 최대 깊이 (기본: 2단계)
