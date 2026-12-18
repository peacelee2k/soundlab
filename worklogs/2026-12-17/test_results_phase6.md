# 6단계 테스트 결과 (2026-12-17)

## 1. 작업 범위
- 기존 실패 테스트 정리 (`tests/test_ui.py`)
- 오류 처리: 네트워크 단절, 없는 곡, 특수문자, 빈 입력
- `run.bat` 원클릭 실행, `requirements.txt`, `requirements-dev.txt`
- 사용자 매뉴얼 `docs/USER_MANUAL.md`

## 2. 수정 파일
| 파일 | 내용 |
| :--- | :--- |
| `tests/test_ui.py` | 실패 원인: `#recipe-section`이 CSS 기본 숨김인데 테스트가 열지 않고 랙 요소를 찾음. 실제 흐름(`openRecipeForSound`)으로 열도록 수정 |
| `app/core/collector.py` | `ExternalServiceError` 추가. 연결 실패와 응답 파싱 실패를 구분. 두 소스 모두 실패할 때만 상위로 전달. MusicBrainz 쿼리 따옴표/역슬래시 이스케이프 |
| `app/api/search.py` | 네트워크 실패 503 + 안내, 곡 없음 404 + 안내, 빈 입력 400, 내부 오류는 상세 노출 없이 500 |
| `app/static/js/app.js` | 상태 코드별 안내 문구, 서버 연결 실패 안내, 빈 입력 alert |
| `run.bat` | 신규. Python 확인, 패키지 자동 설치, `.env` 생성, 브라우저 열기, 서버 실행 |
| `run_app.py` | 콘솔 이모지 제거 (cp949 콘솔에서 UnicodeEncodeError 발생) |
| `requirements.txt`, `requirements-dev.txt` | 신규 |
| `tests/test_error_handling.py` | 신규, 10개 |
| `docs/USER_MANUAL.md` | 신규 |

## 3. 발견 및 수정한 문제
1. `tests/test_ui.py` 기존 실패 (5단계 이전부터): 테스트 기대값 문제였으며 앱 동작은 정상. 테스트를 실제 사용 흐름에 맞춤.
2. `run.bat`이 `'rorlevel'` 오류로 중단: 파일이 LF 줄바꿈이어서 cmd가 `if errorlevel` 구문을 잘못 읽음. CRLF로 저장하여 해결.
3. `run_app.py` 이모지 출력이 cp949 콘솔에서 실패: 이모지 제거 및 `PYTHONUTF8=1` 설정.
4. 수집기가 HTTP 예외를 모두 `None`으로 삼켜 네트워크 단절과 "곡 없음"을 구분할 수 없었음: 예외 분리.
5. 빈 입력 시 검색 버튼이 아무 안내 없이 무시됨: 안내 추가.

## 4. 테스트 결과

### 4-1. 자동 테스트 (`python -m unittest`)
| 모듈 | 결과 |
| :--- | :--- |
| tests.test_analyzer | 통과 |
| tests.test_gear_mapper | 통과 |
| tests.test_library | 통과 |
| tests.test_library_ui | 통과 |
| tests.test_ui | 통과 (이전 실패 해소) |
| tests.test_error_handling | 10/10 통과 (신규) |
| **합계** | **39/39 통과** |

### 4-2. `run.bat` 실행
- `echo. | run.bat`으로 실행하여 확인 (pause 대기 우회)
- 서버 기동 확인: `GET /` 200, `POST /api/search` 200 (Smells Like Teen Spirit / Nirvana)
- 종료: 실행 프로세스 정리 완료

### 4-3. 실제 브라우저 E2E (Playwright, 외부 API 실제 호출, 임시 DB 사용)
| # | 시나리오 | 결과 |
| :--- | :--- | :--- |
| 1 | 메인 페이지 로드 | 통과 |
| 2 | 검색 -> 개요 카드 | 통과 |
| 3 | 5대 분석 카드 5개 | 통과 |
| 4 | 대표 사운드 -> 노브 랙 | 통과 |
| 5 | 수정값 적용 표시 | 통과 |
| 6 | 피드백 적용 | 통과 |
| 7 | 기본 저장 성공 | 통과 |
| 8 | 라이브러리 목록 | 통과 |
| 9 | 라이브러리 상세 | 통과 |
| 10 | 엑셀 다운로드 (11,615 bytes) | 통과 |
| 11 | 없는 곡 -> 안내 문구 | 통과 |
| 12 | 빈 입력 -> 안내 | 통과 |
| 13 | JS 오류 없음 | 통과 |

결과: **13/13 통과**

## 5. 확인하지 못한 항목 (정직한 기록)
- 네트워크 단절 상태의 실제 브라우저 동작은 자동 테스트(모킹)로만 확인했습니다. 실제 인터넷을 끊고 재현하지는 않았습니다.
- `run.bat`의 패키지 자동 설치 분기(`pip install -r requirements.txt`)는 패키지가 이미 설치된 환경에서 실행했기 때문에 실행되지 않았습니다.
- `tests/test_integration.py`는 별도로 실행하지 않았습니다. 같은 흐름을 4-3 E2E에서 실제 외부 API로 확인했습니다.
- 실제 "곡 없음" 응답(404)은 외부 API가 빈 결과를 줄 때만 발생하므로, 실측 대신 모킹으로 검증했습니다.
- 패키징(exe 등)은 수행하지 않았습니다. 현재 배포 형태는 `run.bat` + Python 실행입니다.

## 6. 제외한 항목
- 실제 장비(Guitar Rig 7, Ableton, Kurzweil) 설정 정확도 검증은 이번 단계 범위가 아닙니다. `docs/GEAR_SPECS.md` 기준의 기존 결과를 따릅니다.
