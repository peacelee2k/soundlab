"""AI 레시피 생성기 모킹 테스트 (외부 API 호출 없음)."""
import json
import unittest
from unittest import mock

import requests

from app.core import recipe_generator as rg
from app.core.recipe_generator import GenerationError, RecipeGenerator, build_prompt, _extract_json


def _ok_json(chain):
    return json.dumps({"signal_chain": chain, "uncertainty": ["원곡 장비 미확인"], "basis": ["사운드 설명"]}, ensure_ascii=False)


GOOD_ABLETON = [
    {"module_name": "Saturator", "parameters": [
        {"name": "Drive", "value": "+14.5", "purpose": "클리핑", "tuning_tip": "18dB까지"},
        {"name": "Curve Type", "value": "Sinoid Fold", "purpose": "배음", "tuning_tip": ""},
    ]},
    {"module_name": "Auto Filter", "parameters": [
        {"name": "Frequency", "value": "5.2", "purpose": "고역 롤오프", "tuning_tip": ""},
    ]},
]


def _gen(call, gear="ableton", desc="거친 퍼즈 기타", facts=None, api_key="test-key", provider="gemini"):
    return RecipeGenerator(provider=provider, api_key=api_key).generate(gear, desc, facts, _call=call)


class PromptTest(unittest.TestCase):
    def test_prompt_contains_whitelist_and_no_original_claim_rule(self):
        p = build_prompt("ableton", "거친 퍼즈")
        self.assertIn("Saturator", p)
        self.assertIn("Auto Filter", p)
        self.assertIn("Ableton Live 12 Lite", p)
        self.assertIn("거친 퍼즈", p)

    def test_no_facts_is_stated_in_prompt(self):
        p = build_prompt("kurzweil", "퍼즈")
        self.assertIn("공식 자료 없음", p)


class ExtractJsonTest(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(_extract_json('{"a": 1}'), {"a": 1})

    def test_json_inside_text_is_recovered(self):
        self.assertEqual(_extract_json('설명입니다 {"a": 2} 끝'), {"a": 2})

    def test_garbage_raises(self):
        with self.assertRaises(GenerationError) as ctx:
            _extract_json("그냥 문장")
        self.assertEqual(ctx.exception.code, "invalid_json")

    def test_non_object_raises(self):
        with self.assertRaises(GenerationError):
            _extract_json("[1, 2]")


class GenerateStatusTest(unittest.TestCase):
    def test_success_is_ready_and_labeled_as_suggestion(self):
        r = _gen(lambda *a: _ok_json(GOOD_ABLETON))
        self.assertEqual(r.status, "ready")
        self.assertEqual(r.kind, "ai_suggestion")
        self.assertIn("추천 시작값", r.label)
        self.assertIsNone(r.error)
        self.assertIsNone(r.notice)
        self.assertEqual(len(r.recipe["signal_chain"]), 2)
        self.assertEqual(r.uncertainty, ["원곡 장비 미확인"])

    def test_partial_rejection_is_notice_not_error(self):
        chain = GOOD_ABLETON + [{"module_name": "Magic Fuzz Pedal", "parameters": [{"name": "Fuzz", "value": "9"}]}]
        r = _gen(lambda *a: _ok_json(chain))
        self.assertEqual(r.status, "partial")
        self.assertIsNotNone(r.recipe)
        self.assertIsNone(r.error)
        self.assertIsNotNone(r.notice)
        self.assertEqual(r.rejected[0]["reason"], "module_not_in_whitelist")

    def test_all_invalid_values_yield_error_and_no_recipe(self):
        bad = [{"module_name": "Saturator", "parameters": [{"name": "Drive", "value": "99"}]}]
        r = _gen(lambda *a: _ok_json(bad))
        self.assertEqual(r.status, "error")
        self.assertIsNone(r.recipe)
        self.assertEqual(r.error["code"], "no_valid_parameters")

    def test_unsupported_gear(self):
        r = _gen(lambda *a: _ok_json(GOOD_ABLETON), gear="fender")
        self.assertEqual(r.status, "error")
        self.assertEqual(r.error["code"], "gear_not_supported")

    def test_empty_description(self):
        r = _gen(lambda *a: _ok_json(GOOD_ABLETON), desc="   ")
        self.assertEqual(r.error["code"], "empty_description")


class FailurePathTest(unittest.TestCase):
    """실패 시 임의 값을 만들지 않고 error 와 사유를 돌려주는지 확인."""

    def _assert_error(self, r, code):
        self.assertEqual(r.status, "error")
        self.assertIsNone(r.recipe, "실패인데 레시피가 생성됨")
        self.assertEqual(r.error["code"], code)

    def test_missing_key(self):
        r = _gen(None, api_key="")
        self._assert_error(r, "no_api_key")

    def test_timeout(self):
        def boom(*a):
            raise GenerationError("timeout", "시간 초과")
        self._assert_error(_gen(boom), "timeout")

    def test_bad_json_from_model(self):
        self._assert_error(_gen(lambda *a: "이것은 JSON 이 아닙니다"), "invalid_json")

    def test_http_401_maps_to_auth(self):
        resp = mock.Mock(status_code=401)
        with mock.patch.object(rg.requests, "post", return_value=resp):
            r = RecipeGenerator(provider="gemini", api_key="bad").generate("ableton", "퍼즈")
        self._assert_error(r, "auth")

    def test_http_429_maps_to_rate_limit(self):
        resp = mock.Mock(status_code=429)
        with mock.patch.object(rg.requests, "post", return_value=resp):
            r = RecipeGenerator(provider="openai", api_key="k").generate("ableton", "퍼즈")
        self._assert_error(r, "rate_limit")

    def test_http_500_maps_to_http_error(self):
        resp = mock.Mock(status_code=500)
        with mock.patch.object(rg.requests, "post", return_value=resp):
            r = RecipeGenerator(provider="anthropic", api_key="k").generate("ableton", "퍼즈")
        self._assert_error(r, "http_error")

    def test_network_exception_maps_to_network(self):
        with mock.patch.object(rg.requests, "post", side_effect=requests.ConnectionError("no net")):
            r = RecipeGenerator(provider="gemini", api_key="k").generate("ableton", "퍼즈")
        self._assert_error(r, "network")

    def test_timeout_exception_maps_to_timeout(self):
        with mock.patch.object(rg.requests, "post", side_effect=requests.Timeout("slow")):
            r = RecipeGenerator(provider="gemini", api_key="k").generate("ableton", "퍼즈")
        self._assert_error(r, "timeout")

    def test_unexpected_response_shape(self):
        resp = mock.Mock(status_code=200)
        resp.json.return_value = {"unexpected": True}
        with mock.patch.object(rg.requests, "post", return_value=resp):
            r = RecipeGenerator(provider="gemini", api_key="k").generate("ableton", "퍼즈")
        self._assert_error(r, "bad_response")

    def test_unsupported_provider(self):
        r = RecipeGenerator(provider="mystery", api_key="k").generate("ableton", "퍼즈")
        self._assert_error(r, "unsupported_provider")


class ProviderRequestTest(unittest.TestCase):
    """각 프로바이더 요청 형식과 응답 파싱 (네트워크 모킹)."""

    def _ok_resp(self, body):
        resp = mock.Mock(status_code=200)
        resp.json.return_value = body
        return resp

    def test_gemini_success(self):
        body = {"candidates": [{"content": {"parts": [{"text": _ok_json(GOOD_ABLETON)}]}}]}
        with mock.patch.object(rg.requests, "post", return_value=self._ok_resp(body)) as post:
            r = RecipeGenerator(provider="gemini", api_key="k").generate("ableton", "퍼즈")
        self.assertEqual(r.status, "ready")
        self.assertIn("generativelanguage.googleapis.com", post.call_args[0][0])
        self.assertEqual(post.call_args.kwargs["timeout"], 90.0)

    def test_openai_success(self):
        body = {"choices": [{"message": {"content": _ok_json(GOOD_ABLETON)}}]}
        with mock.patch.object(rg.requests, "post", return_value=self._ok_resp(body)) as post:
            r = RecipeGenerator(provider="openai", api_key="k").generate("ableton", "퍼즈")
        self.assertEqual(r.status, "ready")
        self.assertIn("api.openai.com", post.call_args[0][0])

    def test_anthropic_success(self):
        body = {"content": [{"text": _ok_json(GOOD_ABLETON)}]}
        with mock.patch.object(rg.requests, "post", return_value=self._ok_resp(body)) as post:
            r = RecipeGenerator(provider="anthropic", api_key="k").generate("ableton", "퍼즈")
        self.assertEqual(r.status, "ready")
        self.assertIn("api.anthropic.com", post.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
