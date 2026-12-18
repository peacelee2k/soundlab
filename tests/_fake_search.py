"""브라우저 E2E 테스트용: /api/search 응답을 고정 결과로 대체한다.

서버 키(pickle) 검색은 유료 LLM 호출을 하므로 UI 테스트에서는 호출하지 않는다.
검색 결과 화면 렌더링과 이후 흐름(스튜디오/라이브러리)만 검증한다.
"""
import json


def _dim(content):
    return {"status": "FACT", "content": content, "details": "", "source": "test", "confidence": "high"}


FAKE_ANALYSIS = {
    "track_title": "Smells Like Teen Spirit",
    "artist": "Nirvana",
    "release_year": "1991",
    "genre": "Grunge",
    "harmony": {"key": _dim("F"), "progression": _dim("F-Ab-Bb-Db"), "characteristics": _dim("모달")},
    "rhythm": {"bpm": _dim("116"), "time_signature": _dim("4/4"), "groove_style": _dim("8비트")},
    "instruments": {"primary_instruments": _dim("기타"), "layering": _dim("2기타"), "vocal_style": _dim("절규")},
    "sound": {"tonal_balance": _dim("중역"), "saturation_distortion": _dim("강함"), "spatial_reverb_delay": _dim("건조")},
    "production": {"mix_balance": _dim("밴드 중심"), "producer_engineer": _dim("Butch Vig"), "recording_gear_studio": _dim("Sound City")},
    "key_sounds": [
        {
            "sound_id": "fuzz_guitar",
            "name": "디스토션 리프",
            "instrument_type": "Guitar",
            "role_in_mix": "메인 리프",
            "tonal_characteristics": "거친 중역",
            "playing_technique": "Power chord",
            "effects_applied": ["Distortion"],
            "is_verified": False,
        }
    ],
    "raw_facts_collected": [],
    "analyzer_provider": "test-fixture",
    "analyzed_at": "2026-12-18 00:00:00",
}


def install_fake_search(page):
    """page 의 POST /api/search 요청을 고정 응답으로 바꾼다.

    실제 서버처럼 to_v2() 를 거친 응답(sections 구조)을 보낸다.
    """
    from app.core.analysis_schema import to_v2

    fake_v2 = to_v2(FAKE_ANALYSIS)

    def handler(route):
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"status": "success", "data": fake_v2}, ensure_ascii=False),
        )

    page.route("**/api/search", handler)
