# 📝 작업 일지 (Worklog) - 2026-11-13

## 1. 당일 작업 목표 (0단계: 개발 기획서 및 환경 점검)
- 작업 디렉터리(`C:\Antigravity\261113`) 점검 및 기본 형상 관리(Git) 초기화
- 개발 실행 환경(Python, Git, Node, 브라우저 자동화 등) 점검
- `agent-browser` 스킬 설치 확인 및 실행 가능 여부 테스트
- 신뢰할 수 있는 외부 음악 데이터 소스 대상 직수집(Direct Scraping/API) 동작 검증
- 전체 시스템 개발 기획서(`docs/PROJECT_PLAN.md`) 작성

---

## 2. 환경 점검 및 실행 결과

### 2.1 런타임 및 도구 버전
- **OS:** Windows 11
- **Python:** `3.14.7` (정상 작동 확인)
- **Git:** `2.56.0.windows.3` (`main` 브랜치 초기화 완료)
- **Node.js:** `v24.21.0` / npm `11.19.0`
- **Playwright:** `1.64.0` (Python 패키지 기설치됨)
- **보유 브라우저:** Google Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`), Microsoft Edge

### 2.2 `agent-browser` 환경 점검 결과
1. **스킬 등록:** `~/.gemini/config/skills/agent-browser/SKILL.md` 유저 스코프에 정상 배치 완료.
2. **CLI 설치:** `npm i -g agent-browser` 설치 수행 완료.
3. **실행 제약 발견:** Windows 시스템의 **Device Guard / AppLocker 보안 정책**으로 인해 npm 모듈 내부 바이너리인 `agent-browser-win32-x64.exe` 실행이 차단됨 (`errno: -4094, blocked by your organization's Device Guard policy`).
4. **검증된 대체 방안:** 기설치된 **Python Playwright (Chrome 채널)**를 활용하여 브라우저 자동화 및 데이터 수집을 완벽하게 수행 가능함을 확인 (테스트 성공).

### 2.3 외부 데이터 직수집(비검색엔진) 테스트 결과
- **Wikipedia:** Playwright를 통해 트랙(`Smells Like Teen Spirit`) 페이지에 직접 접근하여 발매일, 녹음 스튜디오, 장르, 크레딧 정보 및 관련 섹션 추출 성공 (차단 없음).
- **MusicBrainz Open API:** 정규 REST 엔드포인트를 통해 아티스트 및 곡 메타데이터 실시간 JSON 응답 수신 성공 (차단 없음).
- **Equipboard:** Cloudflare 보안 게이트(Turnstile) 감지 확인 → 봇 차단 없는 Wikipedia, MusicBrainz, 공식 앨범 라이너 노트 및 Sound On Sound 아카이브를 주요 팩트 소스로 지정하기로 결정.

---

## 3. 생성 및 변경된 파일 목록
- [docs/PROJECT_PLAN.md](file:///C:/Antigravity/261113/docs/PROJECT_PLAN.md): 시스템 전체 개발 기획서 (아키텍처, 6단계 로드맵, 장비 스펙, 데이터 흐름, 위험 관리)
- [.gitignore](file:///C:/Antigravity/261113/.gitignore): Python, DB, Node 관련 임시 파일 제외 설정
- [worklogs/2026-11-13/worklog.md](file:///C:/Antigravity/261113/worklogs/2026-11-13/worklog.md): 본 작업 일지

---

## 4. 발견된 문제 및 제한 사항
1. **Windows Device Guard 제한:** 사용자의 PC 보안 정책상 서명되지 않은 외부 번들 실행파일(`agent-browser-win32-x64.exe`) 구동이 차단됩니다. 따라서 시스템 승인된 Google Chrome 및 Python Playwright 드라이버를 데이터 크롤러 표준으로 확정합니다.
2. **검색엔진 캡차 회피:** 구글/빙 크롤링은 캡차 위험이 크므로, 팩트 수집은 대상 도메인(MusicBrainz, Wikipedia 등) 직접 접속 방식으로 파이프라인을 설계했습니다.

---

## 5. 다음 단계 계획 (1단계 착수 대기)
- **1단계: AI 음악 분석 엔진 실험**
  - 곡명과 아티스트를 입력받아 팩트 소스(MusicBrainz/Wikipedia)에서 실제 데이터 직수집
  - LLM API를 통해 화성, 리듬, 악기, 사운드, 프로덕션의 5대 분석 수행
  - 사실(FACT)과 AI 추정(INFERRED)을 엄격히 구분하여 출력하는 최소 엔진 구현 및 검증
- **사용자 승인 후 1단계 착수 예정**
