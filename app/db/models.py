"""SQLite 스키마 정의.

tracks          : 분석된 곡 (음악 분석 JSON 원본 + 곡 메모)
saved_recipes   : 곡에 저장된 사운드 레시피 (AI 기본 레시피 스냅샷 + 사운드 메모)
param_overrides : 사용자가 수정한 파라미터 값 (AI 추천값과 사용자 값을 함께 보관)
"""

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tracks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    artist        TEXT NOT NULL,
    release_year  TEXT,
    genre         TEXT,
    analysis_json TEXT NOT NULL,
    memo          TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tracks_title_artist
    ON tracks (LOWER(title), LOWER(artist));

CREATE TABLE IF NOT EXISTS saved_recipes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id        INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    gear            TEXT NOT NULL,
    target_gear     TEXT NOT NULL,
    sound_id        TEXT NOT NULL,
    sound_name      TEXT NOT NULL,
    ai_recipe_json  TEXT NOT NULL,
    memo            TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_saved_recipes_track
    ON saved_recipes (track_id);

CREATE TABLE IF NOT EXISTS param_overrides (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id    INTEGER NOT NULL REFERENCES saved_recipes(id) ON DELETE CASCADE,
    module_order INTEGER NOT NULL,
    module_name  TEXT NOT NULL,
    param_name   TEXT NOT NULL,
    ai_value     TEXT NOT NULL,
    user_value   TEXT NOT NULL,
    unit         TEXT NOT NULL DEFAULT '',
    updated_at   TEXT NOT NULL,
    UNIQUE (recipe_id, module_order, param_name)
);

-- 장비 등록 (계획 문서 5장). owner_user_id NULL 이면 공용(시드) 장비.
CREATE TABLE IF NOT EXISTS gear_profiles (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id  INTEGER,
    gear_key       TEXT NOT NULL,
    label          TEXT NOT NULL,
    vendor         TEXT NOT NULL DEFAULT '',
    model          TEXT NOT NULL DEFAULT '',
    version        TEXT NOT NULL DEFAULT '',
    kind           TEXT NOT NULL DEFAULT 'plugin',
    source         TEXT NOT NULL,            -- seed_verified | user_estimated | user_unverified
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    UNIQUE (owner_user_id, gear_key)
);

CREATE TABLE IF NOT EXISTS gear_modules (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id  INTEGER NOT NULL REFERENCES gear_profiles(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    type_label  TEXT NOT NULL DEFAULT '',
    position    INTEGER NOT NULL DEFAULT 0,
    UNIQUE (profile_id, name)
);

CREATE TABLE IF NOT EXISTS gear_params (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id    INTEGER NOT NULL REFERENCES gear_modules(id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    unit         TEXT NOT NULL DEFAULT '',
    min_value    REAL,
    max_value    REAL,
    enum_json    TEXT,                       -- 열거형이면 JSON 배열
    evidence     TEXT NOT NULL,              -- verified | estimated | seed_spec | seed_recipe
    evidence_url TEXT,                       -- verified 는 필수
    evidence_note TEXT,                      -- estimated 는 근거 문장 필수
    UNIQUE (module_id, name)
);

CREATE TABLE IF NOT EXISTS gear_sources (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id   INTEGER NOT NULL REFERENCES gear_profiles(id) ON DELETE CASCADE,
    title        TEXT NOT NULL,
    url          TEXT,
    retrieved_at TEXT NOT NULL
);
"""
