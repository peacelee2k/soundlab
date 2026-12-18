from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class EvidenceStatus(str, Enum):
    FACT = "FACT"            # 공식 크레딧, 발매 정보 등 입증된 사실
    INFERRED = "INFERRED"    # 음악 이론 및 사운드 분석에 기반한 AI 추정/해석
    UNVERIFIED = "UNVERIFIED" # 자료 불충분 또는 음원 미청취로 확정 불가

class AnalysisItem(BaseModel):
    status: EvidenceStatus = Field(description="정보의 검증 상태")
    content: str = Field(description="분석 내용")
    source: Optional[str] = Field(default=None, description="정보 출처 (URL, 크레딧 명세 등)")
    confidence: str = Field(default="보통", description="신뢰도/확신도 (예: 100%(확인됨), 80%(높음), 50%(추정))")
    details: Optional[str] = Field(default=None, description="추가 상세 설명 및 테크니컬 노트")

class HarmonyAnalysis(BaseModel):
    key: AnalysisItem = Field(description="조성 (Key)")
    progression: AnalysisItem = Field(description="대표 코드 진행 (Chord Progression)")
    characteristics: AnalysisItem = Field(description="화성적 특징 및 텐션/선법")

class RhythmAnalysis(BaseModel):
    bpm: AnalysisItem = Field(description="템포 (BPM)")
    time_signature: AnalysisItem = Field(description="박자 (Time Signature)")
    groove_style: AnalysisItem = Field(description="리듬 스타일 및 그루브 특성")

class InstrumentsAnalysis(BaseModel):
    primary_instruments: AnalysisItem = Field(description="주요 악기 구성")
    layering: AnalysisItem = Field(description="악기 레이어링 및 편곡 구조")
    vocal_style: AnalysisItem = Field(description="보컬 특성 및 프로세싱")

class SoundAnalysis(BaseModel):
    tonal_balance: AnalysisItem = Field(description="톤 밸런스 (Dark / Bright / Mid-focused)")
    saturation_distortion: AnalysisItem = Field(description="새추레이션, 디스토션, 질감")
    spatial_reverb_delay: AnalysisItem = Field(description="공간감, 리버브, 딜레이 특성")

class ProductionAnalysis(BaseModel):
    mix_balance: AnalysisItem = Field(description="믹싱 밸런스 및 스테레오 이미지")
    producer_engineer: AnalysisItem = Field(description="프로듀서, 엔지니어, 믹싱 담당자")
    recording_gear_studio: AnalysisItem = Field(description="녹음 스튜디오 및 실제 사용된 주요 장비")

class KeySound(BaseModel):
    sound_id: str = Field(description="사운드 고유 식별자 (예: fuzz_guitar, synth_lead)")
    name: str = Field(description="사운드 명칭")
    instrument_type: str = Field(description="악기 분류 (Guitar, Synth, Bass, Drums 등)")
    role_in_mix: str = Field(description="곡 내 음악적 역할")
    tonal_characteristics: str = Field(description="음색 및 질감 특성")
    playing_technique: str = Field(description="연주 기법 (예: Palm mute, Power chord, Staccato)")
    effects_applied: List[str] = Field(default_factory=list, description="적용된 핵심 이펙트")
    is_verified: bool = Field(default=False, description="실제 크레딧/장비 확인 여부")
    # 계획 6.2 근거 표시. source_text: 수집 자료의 악기 언급에서 만듦. none: 근거 없음.
    evidence_level: str = Field(default="none", description="근거 등급 (source_text | none)")
    evidence_source: Optional[str] = Field(default=None, description="근거 자료의 출처 이름")
    evidence_quote: Optional[str] = Field(default=None, description="근거 문장 발췌")

class MusicAnalysisResult(BaseModel):
    track_title: str
    artist: str
    release_year: Optional[str] = None
    genre: Optional[str] = None
    harmony: HarmonyAnalysis
    rhythm: RhythmAnalysis
    instruments: InstrumentsAnalysis
    sound: SoundAnalysis
    production: ProductionAnalysis
    key_sounds: List[KeySound] = Field(default_factory=list)
    key_sound_notes: List[str] = Field(default_factory=list, description="대표 사운드 추출 안내 (예: 자료 부족)")
    raw_facts_collected: List[Dict[str, str]] = Field(default_factory=list)
    analyzer_provider: str = "unknown"
    analyzed_at: str = ""
    cover_url: Optional[str] = None
