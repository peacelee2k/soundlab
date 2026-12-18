"""수집 재시도/캐시 정책 테스트. 실제 네트워크를 쓰지 않는다 (urlopen 을 가짜로 바꿈)."""
import io
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core import collector as col  # noqa: E402


class _Resp:
    def __init__(self, body: bytes):
        self._b = body

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http_error(code, retry_after=None):
    headers = {"Retry-After": str(retry_after)} if retry_after is not None else {}
    import email.message
    msg = email.message.Message()
    for k, v in headers.items():
        msg[k] = v
    return urllib.error.HTTPError("https://musicbrainz.org/x", code, "err", msg, io.BytesIO(b""))


class CollectorRetryTest(unittest.TestCase):
    def setUp(self):
        col._CACHE.clear()
        self.c = col.MusicDataCollector()
        # 대기 시간 0으로 (테스트 속도)
        self._sleep = mock.patch("app.core.collector.time.sleep")
        self._sleep.start()

    def tearDown(self):
        self._sleep.stop()
        col._CACHE.clear()

    def test_503_then_success_retries(self):
        ok = _Resp(b'{"recordings": []}')
        with mock.patch("urllib.request.urlopen", side_effect=[_http_error(503), ok]) as up:
            out = self.c._http_get_json("https://musicbrainz.org/ws/2/recording?query=a")
        self.assertEqual(out, {"recordings": []})
        self.assertEqual(up.call_count, 2)

    def test_429_respects_retry_after(self):
        ok = _Resp(b'{"ok": 1}')
        with mock.patch("urllib.request.urlopen", side_effect=[_http_error(429, 3), ok]), \
             mock.patch("app.core.collector.time.sleep") as slp:
            self.c._http_get_json("https://en.wikipedia.org/w/api.php?x=1")
        slp.assert_called_with(3.0)

    def test_403_is_not_retried(self):
        with mock.patch("urllib.request.urlopen", side_effect=_http_error(403)) as up:
            with self.assertRaises(col.ExternalServiceError) as cm:
                self.c._http_get_json("https://en.wikipedia.org/w/api.php?x=2")
        self.assertEqual(up.call_count, 1)  # 재시도 없음
        self.assertIn("403", str(cm.exception))

    def test_gives_up_after_max_retries(self):
        errs = [_http_error(503)] * (col._MAX_RETRIES + 1)
        with mock.patch("urllib.request.urlopen", side_effect=errs) as up:
            with self.assertRaises(col.ExternalServiceError):
                self.c._http_get_json("https://musicbrainz.org/ws/2/recording?query=b")
        self.assertEqual(up.call_count, col._MAX_RETRIES + 1)

    def test_network_error_retries_then_raises(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("boom")) as up:
            with self.assertRaises(col.ExternalServiceError):
                self.c._http_get_json("https://musicbrainz.org/ws/2/recording?query=c")
        self.assertEqual(up.call_count, col._MAX_RETRIES + 1)

    def test_same_url_is_cached(self):
        ok = _Resp(b'{"n": 1}')
        url = "https://en.wikipedia.org/w/api.php?x=cache"
        with mock.patch("urllib.request.urlopen", return_value=ok) as up:
            a = self.c._http_get_json(url)
            b = self.c._http_get_json(url)
        self.assertEqual(a, b)
        self.assertEqual(up.call_count, 1)

    def test_non_json_body_returns_none_without_caching(self):
        with mock.patch("urllib.request.urlopen", return_value=_Resp(b"<html>")):
            self.assertIsNone(self.c._http_get_json("https://en.wikipedia.org/w/api.php?x=html"))
        self.assertNotIn("https://en.wikipedia.org/w/api.php?x=html", col._CACHE)


if __name__ == "__main__":
    unittest.main()
