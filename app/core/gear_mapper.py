from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from copy import deepcopy

@dataclass
class ParameterSetting:
    name: str
    value: str
    unit: str
    purpose: str
    tuning_tip: str

@dataclass
class ChainBlock:
    order: int
    module_name: str
    module_type: str
    parameters: List[ParameterSetting]
    is_active: bool = True

@dataclass
class GearRecipe:
    sound_id: str
    sound_name: str
    target_gear: str
    original_gear_reference: str
    alternative_strategy: str
    signal_chain: List[ChainBlock]
    tuning_order: List[str]
    adjustment_notes: List[str] = field(default_factory=list)

class GearMapper:
    """사용자가 보유한 장비(Guitar Rig 7 Player, Ableton Live 12 Lite, Kurzweil PC3)에 맞춰
    사운드 구현 레시피를 생성하고 피드백에 따라 미세 조정하는 엔진"""

    FEEDBACK_PRESETS = {
        "too_harsh": "소리가 너무 날카롭고 쏩니다 (고음역 과다)",
        "too_muddy": "저음이 뭉개지고 명료하지 않습니다 (저음역 과다/부밍)",
        "lacks_sustain": "서스테인이 짧고 배음/퍼즈감이 부족합니다 (게인 부족)",
        "too_dry": "소리가 너무 빳빳하고 공간감이 없습니다 (드라이함)",
    }

    def generate_fuzz_recipe(self, target_gear: str) -> GearRecipe:
        target_gear_clean = target_gear.lower().replace(" ", "_")

        if "guitar_rig" in target_gear_clean:
            return self._recipe_guitar_rig_fuzz()
        elif "ableton" in target_gear_clean:
            return self._recipe_ableton_fuzz()
        elif "kurzweil" in target_gear_clean:
            return self._recipe_kurzweil_fuzz()
        else:
            # 기본값: Guitar Rig 7 Player
            return self._recipe_guitar_rig_fuzz()

    def _recipe_guitar_rig_fuzz(self) -> GearRecipe:
        chain = [
            ChainBlock(
                order=1,
                module_name="Noise Gate",
                module_type="Dynamics / Utility",
                parameters=[
                    ParameterSetting("Threshold", "-48", "dB", "하이게인 퍼즈 시 발생하는 앰프 험 노이즈 차단", "연주하지 않을 때 잡음이 사라질 때까지 노브를 시계방향으로 올리세요."),
                    ParameterSetting("Release", "35", "ms", "서스테인 끝부분이 부자연스럽게 잘리지 않도록 유지", "서스테인이 끊기면 값을 50ms 이상으로 늘리세요.")
                ]
            ),
            ChainBlock(
                order=2,
                module_name="Skreamer (Overdrive)",
                module_type="Pre-Drive Booster",
                parameters=[
                    ParameterSetting("Drive", "8.5", "0~10", "Jump 앰프 앞단에서 강한 클리핑과 중음역 부스트를 유도하여 Fuzz 질감 형성", "더 지저분하고 찌그러진 질감을 원하면 9.5까지 올리세요."),
                    ParameterSetting("Tone", "4.0", "0~10", "고음역대의 날카로운 모래알 소리를 억제하고 두터운 중음역 확보", "기타 픽업이 어둡다면 5.5로 올려 밝기를 더하세요."),
                    ParameterSetting("Bass", "6.5", "0~10", "파워코드 연주 시 묵직한 바디감 보강", "저음이 벙벙대면 5.0 이하로 줄이세요."),
                    ParameterSetting("Volume", "8.0", "0~10", "앰프 인풋으로 들어가는 신호 레벨을 극대화(Hot Signal)", "7~9 사이로 유지하여 앰프를 강하게 푸시하세요.")
                ]
            ),
            ChainBlock(
                order=3,
                module_name="Jump (JCM800 Amp Head)",
                module_type="High-Gain Crunch Amp",
                parameters=[
                    ParameterSetting("Pre-Amp / Gain", "7.5", "0~10", "브리티시 진공관 크런치 게인 확보", "Skreamer와 결합하여 묵직한 벽(Wall of Fuzz)을 생성합니다."),
                    ParameterSetting("Master", "8.0", "0~10", "파워앰프 새추레이션 및 음압 유도", "낮추면 소리가 얇아지므로 최소 7 이상 권장합니다."),
                    ParameterSetting("Bass", "5.5", "0~10", "캐비닛 저역 펀치", "스피커 떨림을 고려해 5~6 사이가 최적입니다."),
                    ParameterSetting("Mid", "7.0", "0~10", "믹스를 뚫고 나오는 기타의 핵심 코어 톤", "절대 깎지(Scoop) 말고 6.5~7.5로 두텁게 유지하세요."),
                    ParameterSetting("Treble", "4.5", "0~10", "퍼즈의 거친 고음 제어", "피크 피킹 소리가 귀를 찌르지 않도록 절제합니다."),
                    ParameterSetting("Presence", "4.0", "0~10", "최상단 에어감 및 어택감", "소리가 답답하면 5.0까지 소폭 올리세요.")
                ]
            ),
            ChainBlock(
                order=4,
                module_name="Matched Cabinet (4x12)",
                module_type="Speaker Cabinet IR",
                parameters=[
                    ParameterSetting("Air", "25", "%", "마이크와 스피커 사이의 자연스러운 룸 공간감", "너무 올리면 드라이브가 흐려지므로 20~30%가 적당합니다."),
                    ParameterSetting("Treble", "5.0", "0~10", "스피커 콘의 최종 고음 밸런스", "5.0 기본값 유지 권장.")
                ]
            ),
            ChainBlock(
                order=5,
                module_name="Studio Reverb",
                module_type="Ambience / Space",
                parameters=[
                    ParameterSetting("Mix (Dry/Wet)", "12", "%", "스튜디오 라이브 룸의 은은한 반사음만 추가", "코러스 파트의 에너지를 위해 15%를 넘지 않도록 절제하세요."),
                    ParameterSetting("Decay", "1.2", "s", "짧은 룸 잔향 시간", "0.8~1.4초 사이로 타이트하게 세팅합니다.")
                ]
            )
        ]

        return GearRecipe(
            sound_id="fuzz_chorus_guitar",
            sound_name="너바나 스타일 코러스 퍼즈 기타 (Fuzz Rhythm Guitar)",
            target_gear="Native Instruments Guitar Rig 7 Player (무료 버전)",
            original_gear_reference="Kurt Cobain의 Boss DS-1 / Electro-Harmonix Big Muff + Mesa/Boogie Studio Preamp + Marshall 4x12",
            alternative_strategy="Guitar Rig 7 Player 무료 버전에는 Big Muff 전용 퍼즈가 없으므로, Skreamer의 Drive와 Output 레벨을 높여 Jump(JCM800) 진공관 앰프 헤드를 오버드라이브로 극한까지 밀어붙여(Saturate) 두터운 퍼즈 벽을 합성합니다.",
            signal_chain=chain,
            tuning_order=[
                "1. Jump 앰프의 Mid(7.0)와 Master(8.0)를 먼저 고정하여 기본 펀치감을 잡습니다.",
                "2. Skreamer의 Drive를 8.5로 올려 거친 퍼즈 입자감이 살아나는지 확인합니다.",
                "3. Skreamer의 Tone(4.0)과 Jump의 Treble(4.5)로 귀를 찌르는 모래알 소리를 다듬습니다.",
                "4. Noise Gate의 Threshold로 연주 중단 시 험 노이즈를 컷오프합니다."
            ]
        )

    def _recipe_ableton_fuzz(self) -> GearRecipe:
        chain = [
            ChainBlock(
                order=1,
                module_name="EQ Eight",
                module_type="Pre-Tone Shaper",
                parameters=[
                    ParameterSetting("Band 1 (High Pass)", "85", "Hz", "불필요한 초저역 럼블 제거 및 퍼즈가 뭉개지는 것 방지", "4x12 캐비닛 주파수 이전의 서브우퍼 영역을 정돈합니다."),
                    ParameterSetting("Band 4 (Mid Peak)", "+2.5", "dB", "800Hz 영역을 부스트하여 퍼즈 클리핑 시 단단한 알맹이 형성", "Q: 1.2로 설정하세요.")
                ]
            ),
            ChainBlock(
                order=2,
                module_name="Saturator",
                module_type="Fuzz Distortion Engine",
                parameters=[
                    ParameterSetting("Drive", "+14.5", "dB", "강력한 파형 클리핑으로 전형적인 빈티지 퍼즈 질감 생성", "더 하드코어한 퍼즈를 원하면 +18dB까지 증폭하세요."),
                    ParameterSetting("Curve Type", "Sinoid Fold", "Mode", "파형을 접어주는(Wavefolding) 특성으로 클래식 실리콘 퍼즈의 거친 배음 유도", "조금 더 부드러운 오버드라이브를 원하면 'Analog Clip'을 선택하세요."),
                    ParameterSetting("Base", "-2.0", "dB", "저역 배음 찌그러짐을 살짝 억제해 펀치감 보존", "저음이 깨지면 -4dB까지 내리세요."),
                    ParameterSetting("Output", "-9.5", "dB", "Drive로 인해 폭발한 볼륨을 원 신호 레벨과 매칭", "우측 상단 Dry/Wet 토글로 바이패스와 레벨을 일치시키세요.")
                ]
            ),
            ChainBlock(
                order=3,
                module_name="Auto Filter",
                module_type="Speaker Simulator Filter",
                parameters=[
                    ParameterSetting("Filter Type", "Lowpass (12dB)", "Mode", "기타 스피커의 고음 롤오프 특성(6kHz 이상 급감) 에뮬레이션", "스피커 캐비닛이 없는 DAW 환경에서 귀를 찌르는 디지털 쇳소리를 완벽히 제거합니다."),
                    ParameterSetting("Frequency", "5.2", "kHz", "스피커 콘의 컷오프 주파수", "소리가 답답하면 6.0kHz, 너무 쏘면 4.5kHz로 조절하세요."),
                    ParameterSetting("Circuit Type", "MS2", "Mode", "아날로그 신스 필터의 따뜻한 공진 특성 추가", "드라이브를 살짝 머금어 소리가 둥글어집니다.")
                ]
            ),
            ChainBlock(
                order=4,
                module_name="Compressor",
                module_type="Dynamics / Sustain",
                parameters=[
                    ParameterSetting("Ratio", "3.5:1", "Ratio", "퍼즈의 서스테인 꼬리를 길게 유지", "어택 후 음이 자연스럽게 이어집니다."),
                    ParameterSetting("Attack", "18", "ms", "기타 피킹 트랜지언트(타건감)를 살리기 위해 느린 어택 설정", "너무 빠르면 피킹 펀치가 죽습니다."),
                    ParameterSetting("Release", "85", "ms", "자연스러운 릴리즈", "서스테인 조절용.")
                ]
            ),
            ChainBlock(
                order=5,
                module_name="Reverb",
                module_type="Room Ambience",
                parameters=[
                    ParameterSetting("Decay Time", "1.1", "s", "작은 스튜디오 라이브 룸 잔향", "드럼 룸과 어우러지도록 세팅."),
                    ParameterSetting("Dry/Wet", "14", "%", "드라이한 록 믹스를 위해 소량만 블렌딩", "10~15% 권장.")
                ]
            )
        ]

        return GearRecipe(
            sound_id="fuzz_chorus_guitar",
            sound_name="에이블톤 내장 이펙트 퍼즈 기타 (Ableton Native Fuzz)",
            target_gear="Ableton Live 12 Lite",
            original_gear_reference="Kurt Cobain의 Boss DS-1 / Electro-Harmonix Big Muff + Mesa Studio Preamp",
            alternative_strategy="Ableton Live 12 Lite 내장 'Saturator'의 Sinoid Fold 커브 모드를 활용하면 전용 Fuzz 페달 없이도 순수 DSP 파형 왜곡을 통해 정통 실리콘 퍼즈의 지저분하고 꽉 찬 배음을 완벽히 모사할 수 있습니다. 뒤이어 Auto Filter(5.2kHz LP)로 캐비닛의 고역 롤오프를 에뮬레이션합니다.",
            signal_chain=chain,
            tuning_order=[
                "1. Saturator의 Curve를 'Sinoid Fold'로 설정하고 Drive를 +14.5dB까지 올립니다.",
                "2. Auto Filter를 켜고 5.2kHz Lowpass를 걸어 디지털 쇳소리를 정돈합니다.",
                "3. EQ Eight에서 85Hz 이하를 High Pass로 잘라내어 킥 드럼과의 저역 충돌을 막습니다.",
                "4. Saturator의 Output을 -9.5dB로 내려 트랙 클리핑(빨간불)이 뜨지 않도록 게인 스테이징합니다."
            ]
        )

    def _recipe_kurzweil_fuzz(self) -> GearRecipe:
        chain = [
            ChainBlock(
                order=1,
                module_name="Program Selection (PC3)",
                module_type="Sound ROM Source",
                parameters=[
                    ParameterSetting("Base Program", "#169 Lead Guitar", "Program", "기본 디스토션 기타 PCM 웨이브폼 로드", "더 두터운 파워코드를 원하면 #174 Power Chords를 선택하세요."),
                    ParameterSetting("VA1 Oscillator Layer", "Sawtooth (Saw)", "Osc", "필요 시 레이어 2에 아날로그 톱니파를 혼합해 퍼즈의 신스적인 날카로움 보강", "혼합 레벨은 -6dB 권장.")
                ]
            ),
            ChainBlock(
                order=2,
                module_name="KDFX Distortion",
                module_type="KDFX Insert FX",
                parameters=[
                    ParameterSetting("Algorithm", "Parametric Overdrive", "Type", "PC3의 고품질 KDFX 왜곡 알고리즘", "풍부한 2차 배음 발생."),
                    ParameterSetting("Drive", "28", "dB", "강한 퍼즈 클리핑 유도", "슬라이더 1번에 할당하여 실시간 조작."),
                    ParameterSetting("Treble Cut", "4.8", "kHz", "신스 건반 특유의 날카로운 앨리어싱 고음 필터링", "스피커 캐비닛 효과.")
                ]
            ),
            ChainBlock(
                order=3,
                module_name="Physical Sliders (실시간 컨트롤러)",
                module_type="Hardware Controls",
                parameters=[
                    ParameterSetting("Slider 1 (Fuzz Drive)", "105", "0~127", "퍼즈의 디스토션 양 실시간 조절", "연주 중 코러스 파트 진입 시 위로 밀어올림."),
                    ParameterSetting("Slider 2 (Tone Cut)", "64", "0~127", "음색의 밝기 조절", "중간값(64)에서 시작하여 귀로 듣고 미세 조정."),
                    ParameterSetting("Slider 3 (Mid Punch)", "90", "0~127", "800Hz 대역 부스트", "두터운 바디감 형성."),
                    ParameterSetting("Slider 4 (Reverb Mix)", "20", "0~127", "KDFX 룸 리버브 믹스량", "드라이한 연출을 위해 낮게 유지.")
                ]
            )
        ]

        return GearRecipe(
            sound_id="fuzz_chorus_guitar",
            sound_name="커즈와일 PC3 건반 퍼즈 기타 패치 (PC3 VAST Fuzz Guitar)",
            target_gear="Kurzweil PC3 (Hardware Workstation)",
            original_gear_reference="Kurt Cobain의 Fuzz Guitar 톤",
            alternative_strategy="PC3의 내장 롬 기타 샘플(#169)에 KDFX Parametric Overdrive를 최대 드라이브로 걸고, 슬라이더 1~4번에 파라미터를 매핑하여 건반 연주자도 록 밴드의 거친 퍼즈 기타 파워코드를 생생하게 재현하도록 구성합니다.",
            signal_chain=chain,
            tuning_order=[
                "1. Program #169 또는 #174를 불러옵니다.",
                "2. KDFX Insert FX를 'Parametric Overdrive'로 설정하고 Drive를 28dB로 높입니다.",
                "3. 슬라이더 1(Drive: 105), 슬라이더 2(Tone: 64), 슬라이더 3(Mid: 90)을 맞춥니다.",
                "4. 건반 벨로시티를 강하게 쳐서 기타의 강력한 다운스트로크 파워를 시뮬레이션합니다."
            ]
        )

    def apply_feedback_tuning(self, recipe: GearRecipe, feedback_key_or_text: str) -> GearRecipe:
        """사용자의 사운드 불만족 피드백에 따라 파라미터 값을 지능적으로 오버라이드"""
        tuned = deepcopy(recipe)
        fb_key = feedback_key_or_text.lower().strip()
        gear_type = tuned.target_gear.lower().replace(" ", "_")

        # 1. 소리가 너무 날카로워요 (Too Harsh / Bright)
        if "harsh" in fb_key or "날카" in fb_key or "쏩니다" in fb_key or "bright" in fb_key:
            if "guitar" in gear_type:
                self._update_param(tuned, "Jump", "Treble", "3.2", "피드백 반영: 날카로운 고음역 -1.3 억제")
                self._update_param(tuned, "Jump", "Presence", "2.5", "피드백 반영: 초고음 엣지 -1.5 억제")
                self._update_param(tuned, "Skreamer", "Tone", "3.0", "피드백 반영: 오버드라이브 톤 -1.0 절제")
            elif "ableton" in gear_type:
                self._update_param(tuned, "Auto Filter", "Frequency", "4.2", "피드백 반영: LP 컷오프를 5.2kHz에서 4.2kHz로 낮춤")
            elif "kurzweil" in gear_type:
                self._update_param(tuned, "Physical Sliders", "Slider 2 (Tone Cut)", "45", "피드백 반영: 고음 밝기 슬라이더 64 -> 45 하향")
            tuned.adjustment_notes.append("🛠️ 피드백 적용: 고음역대 자극 완화 (Treble/Filter 컷오프 하향 조정 완료)")

        # 2. 저음이 뭉개져요 (Too Muddy / Boomy)
        elif "muddy" in fb_key or "뭉개" in fb_key or "저음" in fb_key or "boomy" in fb_key:
            if "guitar" in gear_type:
                self._update_param(tuned, "Jump", "Bass", "4.0", "피드백 반영: 저음 부밍 억제를 위해 5.5 -> 4.0 하향")
                self._update_param(tuned, "Skreamer", "Bass", "5.0", "피드백 반영: 프리드라이브 저역 6.5 -> 5.0 감소")
            elif "ableton" in gear_type:
                self._update_param(tuned, "EQ Eight", "Band 1 (High Pass)", "110", "피드백 반영: 컷오프를 85Hz에서 110Hz로 올려 저역 정리")
                self._update_param(tuned, "Saturator", "Base", "-4.0", "피드백 반영: 저역 배음 클리핑 -2dB 추가 감쇄")
            elif "kurzweil" in gear_type:
                self._update_param(tuned, "Physical Sliders", "Slider 3 (Mid Punch)", "105", "피드백 반영: 저음 뭉침 대비 중음역 명료도 강화")
            tuned.adjustment_notes.append("🛠️ 피드백 적용: 저역 뭉침 개선 (Low-cut 상향 및 Bass 게인 감쇄 완료)")

        # 3. 서스테인/배음이 부족해요 (Lacks Sustain)
        elif "sustain" in fb_key or "부족" in fb_key or "약해" in fb_key or "게인" in fb_key:
            if "guitar" in gear_type:
                self._update_param(tuned, "Skreamer", "Drive", "9.5", "피드백 반영: 드라이브를 8.5에서 9.5로 올려 배음 극대화")
                self._update_param(tuned, "Jump", "Pre-Amp / Gain", "8.5", "피드백 반영: 앰프 게인 7.5 -> 8.5 증폭")
            elif "ableton" in gear_type:
                self._update_param(tuned, "Saturator", "Drive", "+18.0", "피드백 반영: 드라이브를 +14.5dB에서 +18.0dB로 증폭")
                self._update_param(tuned, "Compressor", "Ratio", "5.0:1", "피드백 반영: 컴프레서 압축률을 높여 서스테인 연장")
            elif "kurzweil" in gear_type:
                self._update_param(tuned, "Physical Sliders", "Slider 1 (Fuzz Drive)", "120", "피드백 반영: Fuzz Drive 슬라이더 105 -> 120 상향")
            tuned.adjustment_notes.append("🛠️ 피드백 적용: 서스테인 및 배음 강화 (Drive/Gain 및 Compression 강화 완료)")

        # 4. 공간감이 부족해요 (Too Dry)
        elif "dry" in fb_key or "공간" in fb_key or "빳빳" in fb_key or "reverb" in fb_key:
            if "guitar" in gear_type:
                self._update_param(tuned, "Matched Cabinet", "Air", "40", "피드백 반영: 룸 에어감 25% -> 40% 확장")
                self._update_param(tuned, "Studio Reverb", "Mix (Dry/Wet)", "22", "피드백 반영: 리버브 믹스 12% -> 22% 증가")
            elif "ableton" in gear_type:
                self._update_param(tuned, "Reverb", "Decay Time", "1.8", "피드백 반영: 잔향 시간을 1.1s -> 1.8s 연장")
                self._update_param(tuned, "Reverb", "Dry/Wet", "24", "피드백 반영: 리버브 믹스 14% -> 24% 증가")
            elif "kurzweil" in gear_type:
                self._update_param(tuned, "Physical Sliders", "Slider 4 (Reverb Mix)", "45", "피드백 반영: 리버브 믹스 슬라이더 20 -> 45 상향")
            tuned.adjustment_notes.append("🛠️ 피드백 적용: 공간감 및 앰비언스 보강 (Reverb Mix/Decay 확장 완료)")

        return tuned

    def _update_param(self, recipe: GearRecipe, module_name: str, param_name: str, new_val: str, new_tip: str):
        for block in recipe.signal_chain:
            if module_name.lower() in block.module_name.lower():
                for p in block.parameters:
                    if param_name.lower() in p.name.lower():
                        p.value = new_val
                        p.tuning_tip = f"[{new_tip}] (이전 설정에서 수정됨)"
                        return
