"""pickle(OpenAI 호환 게이트웨이) 프로바이더 테스트. 실제 네트워크 호출 없이 requests.post 를 mock 한다."""
import json
import unittest
from unittest import mock

from app.config import settings
from app.core import recipe_generator as rg
from app.core.analyzer import MusicAnalyzer, TrackContext


def _fake_response(status: int, body: dict):
    resp = mock.Mock()
    resp.status_code = status
    resp.json.return_value = body
    return resp


class PickleRecipeProviderTest(unittest.TestCase):
    def test_api_key_lookup_uses_pickle_key(self):
        with mock.patch.object(settings, "PICKLE_API_KEY", "test-key"):
            self.assertEqual(rg._api_key_for("pickle"), "test-key")

    def test_call_uses_base_url_model_and_bearer_auth(self):
        body = {"choices": [{"message": {"content": "{\"ok\": true}"}}]}
        with mock.patch.object(settings, "PICKLE_BASE_URL", "https://example.test/v1/"), \
             mock.patch.object(settings, "PICKLE_MODEL", "anthropic/claude-haiku-5.5"), \
             mock.patch.object(rg.requests, "post", return_value=_fake_response(200, body)) as post:
            text = rg._call_provider("pickle", "test-key", "prompt", 5.0)

        self.assertEqual(text, "{\"ok\": true}")
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://example.test/v1/chat/completions")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(kwargs["json"]["model"], "anthropic/claude-haiku-5.5")
        self.assertEqual(kwargs["json"]["messages"][0]["role"], "system")

    def test_auth_error_maps_to_generation_error(self):
        with mock.patch.object(rg.requests, "post", return_value=_fake_response(401, {})):
            with self.assertRaises(rg.GenerationError) as ctx:
                rg._call_provider("pickle", "bad", "p", 5.0)
        self.assertEqual(ctx.exception.code, "auth")

    def test_bad_shape_maps_to_bad_response(self):
        with mock.patch.object(rg.requests, "post", return_value=_fake_response(200, {"nope": 1})):
            with self.assertRaises(rg.GenerationError) as ctx:
                rg._call_provider("pickle", "k", "p", 5.0)
        self.assertEqual(ctx.exception.code, "bad_response")


class PickleAnalyzerProviderTest(unittest.TestCase):
    def test_analyzer_pickle_parses_json_from_content(self):
        content = "분석 결과입니다: {\"track\": \"x\"}"
        body = {"choices": [{"message": {"content": content}}]}
        analyzer = MusicAnalyzer(api_key="k", provider="pickle")
        with mock.patch("app.core.analyzer.requests.post", return_value=_fake_response(200, body)):
            result = analyzer._call_pickle("prompt")
        self.assertEqual(result, {"track": "x"})

    def test_analyzer_pickle_returns_none_without_key(self):
        with mock.patch.object(settings, "PICKLE_API_KEY", None):
            analyzer = MusicAnalyzer(api_key="", provider="pickle")
            with mock.patch("app.core.analyzer.requests.post") as post:
                self.assertIsNone(analyzer._call_pickle("prompt"))
                post.assert_not_called()

    def test_analyzer_pickle_logs_http_failure_without_key(self):
        analyzer = MusicAnalyzer(api_key="secret-key-123", provider="pickle")
        with mock.patch("app.core.analyzer.requests.post", return_value=_fake_response(503, {})), \
             self.assertLogs("app.core.analyzer", level="WARNING") as logs:
            self.assertIsNone(analyzer._call_pickle("prompt"))
        joined = "\n".join(logs.output)
        self.assertIn("HTTP 503", joined)
        self.assertNotIn("secret-key-123", joined)

    def test_analyzer_pickle_logs_timeout(self):
        import requests as _requests
        analyzer = MusicAnalyzer(api_key="k", provider="pickle")
        with mock.patch("app.core.analyzer.requests.post", side_effect=_requests.Timeout()), \
             self.assertLogs("app.core.analyzer", level="WARNING") as logs:
            self.assertIsNone(analyzer._call_pickle("prompt"))
        self.assertIn("timeout", "\n".join(logs.output))

    def test_analyzer_pickle_logs_missing_json(self):
        body = {"choices": [{"message": {"content": "JSON 이 없는 응답"}}]}
        analyzer = MusicAnalyzer(api_key="k", provider="pickle")
        with mock.patch("app.core.analyzer.requests.post", return_value=_fake_response(200, body)), \
             self.assertLogs("app.core.analyzer", level="WARNING") as logs:
            self.assertIsNone(analyzer._call_pickle("prompt"))
        self.assertIn("no JSON object", "\n".join(logs.output))

    def test_default_provider_is_pickle(self):
        self.assertEqual(settings.DEFAULT_PROVIDER, "pickle")


if __name__ == "__main__":
    unittest.main()
