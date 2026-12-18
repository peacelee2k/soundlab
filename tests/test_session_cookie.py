"""세션 쿠키 속성 테스트: 기본은 HTTP 로컬 호환(Secure 없음), SOUNDCRAFT_COOKIE_SECURE=1이면 Secure 부착."""
import importlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_tmp = tempfile.TemporaryDirectory()
os.environ.setdefault("SOUNDCRAFT_DB_PATH", str(Path(_tmp.name) / "cookie.db"))

from fastapi import Response  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.v2 import api as v2api  # noqa: E402


class SessionCookieTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def _login_cookie_header(self, secure_flag):
        with patch.object(v2api, "COOKIE_SECURE", secure_flag):
            email = f"cookie_{int(secure_flag)}@example.com"
            c = TestClient(app)
            c.post("/api/v2/auth/signup", json={"email": email, "password": "cookie-pass-1234", "display_name": "c"})
            r = c.post("/api/v2/auth/login", json={"email": email, "password": "cookie-pass-1234"})
            return r.headers.get("set-cookie", "")

    def test_default_has_no_secure_flag_and_keeps_httponly_lax(self):
        header = self._login_cookie_header(False)
        self.assertIn("HttpOnly", header)
        self.assertIn("SameSite=lax", header)
        self.assertNotIn("Secure", header)

    def test_secure_flag_when_enabled(self):
        header = self._login_cookie_header(True)
        self.assertIn("Secure", header)
        self.assertIn("HttpOnly", header)

    def test_env_var_parsing(self):
        with patch.dict(os.environ, {"SOUNDCRAFT_COOKIE_SECURE": "1"}):
            importlib.reload(v2api)
            self.assertTrue(v2api.COOKIE_SECURE)
        with patch.dict(os.environ, {"SOUNDCRAFT_COOKIE_SECURE": "0"}):
            importlib.reload(v2api)
            self.assertFalse(v2api.COOKIE_SECURE)
        importlib.reload(v2api)


if __name__ == "__main__":
    unittest.main()