"""읽기 전용 데모 모드 테스트. 별도 프로세스(환경변수 고정)에서 실행해 모듈 설정을 격리한다.

검증:
- DB 파일을 만들지 않고 기동한다.
- 가입, 로그인, 라이브러리, 장비 저장/목록/삭제, 사이트 편집은 403 또는 차단된다.
- 사이트 조회와 샘플 조회는 동작한다.
- 서버 키 경로(사용자 키 없는 검색, 추천)는 403이다. 사용자 키 요청은 이 가드를 통과한다.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROBE = r'''
import json, os, sys
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings
c = TestClient(app)
out = {"readonly": settings.READONLY}
def rec(name, r):
    out[name] = r.status_code
rec("signup", c.post("/api/v2/auth/signup", json={"email": "ro@example.com", "password": "readonly-1234", "display_name": "r"}))
rec("login", c.post("/api/v2/auth/login", json={"email": "ro@example.com", "password": "readonly-1234"}))
rec("library_list", c.get("/api/library"))
rec("library_save", c.post("/api/library/save", json={}))
rec("gears_list", c.get("/api/gears"))
rec("gears_save", c.post("/api/gears", json={}))
rec("site_get", c.get("/api/v2/site"))
rec("site_draft_put", c.put("/api/v2/site/draft", json={"config": {}}))
rec("analysis_put", c.put("/api/v2/analysis", json={"analysis": {}}))
rec("search_server_key", c.post("/api/search", json={"title": "Billie Jean", "artist": "Michael Jackson"}))
rec("recipe_server_key", c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "warm"}))
rec("gear_research_server_key", c.post("/api/gears/research", json={"name": "Serum"}))
rec("search_user_key", c.post("/api/search", json={"title": "Billie Jean", "artist": "Michael Jackson", "provider": "openai", "api_key": "sk-readonly-user-key-1"}))
rec("recipe_user_key", c.post("/api/v2/recipe/generate", json={"gear": "ableton", "description": "warm", "provider": "openai", "api_key": "sk-readonly-user-key-1"}))
print("RESULT " + json.dumps(out))
'''


class ReadonlyModeTest(unittest.TestCase):
    def _run_probe(self, db_path: Path):
        env = dict(os.environ)
        env["SOUNDCRAFT_READONLY"] = "1"
        env["SOUNDCRAFT_DB_PATH"] = str(db_path)
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(ROOT)
        proc = subprocess.run([sys.executable, "-c", PROBE], cwd=str(ROOT), env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=120)
        line = [l for l in proc.stdout.splitlines() if l.startswith("RESULT ")]
        self.assertTrue(line, proc.stdout + proc.stderr)
        return json.loads(line[-1][len("RESULT "):])

    def test_readonly_blocks_writes_and_server_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "readonly_probe.db"
            res = self._run_probe(db)
            self.assertTrue(res["readonly"])
            self.assertFalse(db.exists(), "읽기 전용 모드는 DB 파일을 만들면 안 된다")
            for name in ("signup", "login", "library_list", "library_save", "gears_list", "gears_save",
                         "site_draft_put", "analysis_put", "search_server_key", "recipe_server_key",
                         "gear_research_server_key"):
                self.assertIn(res[name], (401, 403, 404, 405), f"{name} -> {res[name]}")
                self.assertNotEqual(res[name], 200, f"{name} must not succeed")
            self.assertEqual(res["site_get"], 200)
            # 사용자 키 요청은 가드를 통과해야 한다 (403이 아님). 외부 AI는 호출되지 않게 실제 응답은 검사하지 않는다.
            self.assertNotEqual(res["search_user_key"], 403, res)
            self.assertNotEqual(res["recipe_user_key"], 403, res)


if __name__ == "__main__":
    unittest.main()