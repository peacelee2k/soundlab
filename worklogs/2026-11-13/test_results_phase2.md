# 🎛️ 2단계 테스트 결과 보고서 (사운드 구현 도우미 - 퍼즈 기타)

> **테스트 일시:** 2026-11-13  
> **검증 대상:** 첫 실험 사운드 **퍼즈 기타 (Fuzz Guitar)**  
> **검증 장비:** Guitar Rig 7 Player(무료), Ableton Live 12 Lite, Kurzweil PC3  
> **검증 항목:** 장비별 허용 기능 매핑, 이펙트 체인, 노브 파라미터 값, 조절 이유, 피드백 기반 미세 조정

---

## 1. 장비 1: Native Instruments Guitar Rig 7 Player (무료 버전)

```text
================================================================================
🎛️ [SoundCraft 2단계: 사운드 구현 가이드] 너바나 스타일 코러스 퍼즈 기타 (Fuzz Rhythm Guitar)
   타겟 장비: Native Instruments Guitar Rig 7 Player (무료 버전)
================================================================================

📜 [원곡 실제 장비 레퍼런스]
   • Kurt Cobain의 Boss DS-1 / Electro-Harmonix Big Muff + Mesa/Boogie Studio Preamp + Marshall 4x12

💡 [대체 구현 전략 (Alternative Strategy)]
   • Guitar Rig 7 Player 무료 버전에는 Big Muff 전용 퍼즈가 없으므로, Skreamer의 Drive와 Output 레벨을 높여 Jump(JCM800) 진공관 앰프 헤드를 오버드라이브로 극한까지 밀어붙여(Saturate) 두터운 퍼즈 벽을 합성합니다.

🔌 [신호 흐름 및 이펙트 체인 (Signal Chain)]

   [Step 1] Noise Gate (Dynamics / Utility)
      • Threshold: [ -48 dB ] - 목적: 하이게인 퍼즈 시 발생하는 앰프 험 노이즈 차단
      • Release: [ 35 ms ] - 목적: 서스테인 끝부분이 부자연스럽게 잘리지 않도록 유지

   [Step 2] Skreamer (Overdrive) (Pre-Drive Booster)
      • Drive: [ 8.5 (0~10) ] - 목적: Jump 앰프 앞단에서 강한 클리핑과 중음역 부스트를 유도하여 Fuzz 질감 형성
      • Tone: [ 4.0 (0~10) ] - 목적: 고음역대의 날카로운 모래알 소리를 억제하고 두터운 중음역 확보
      • Bass: [ 6.5 (0~10) ] - 목적: 파워코드 연주 시 묵직한 바디감 보강
      • Volume: [ 8.0 (0~10) ] - 목적: 앰프 인풋으로 들어가는 신호 레벨을 극대화(Hot Signal)

   [Step 3] Jump (JCM800 Amp Head) (High-Gain Crunch Amp)
      • Pre-Amp / Gain: [ 7.5 (0~10) ] - 목적: 브리티시 진공관 크런치 게인 확보
      • Master: [ 8.0 (0~10) ] - 목적: 파워앰프 새추레이션 및 음압 유도
      • Bass: [ 5.5 (0~10) ] - 목적: 캐비닛 저역 펀치
      • Mid: [ 7.0 (0~10) ] - 목적: 믹스를 뚫고 나오는 기타의 핵심 코어 톤
      • Treble: [ 4.5 (0~10) ] - 목적: 퍼즈의 거친 고음 제어
      • Presence: [ 4.0 (0~10) ] - 목적: 최상단 에어감 및 어택감

   [Step 4] Matched Cabinet (4x12) (Speaker Cabinet IR)
      • Air: [ 25 % ] - 목적: 마이크와 스피커 사이의 자연스러운 룸 공간감
      • Treble: [ 5.0 (0~10) ] - 목적: 스피커 콘의 최종 고음 밸런스

   [Step 5] Studio Reverb (Ambience / Space)
      • Mix (Dry/Wet): [ 12 % ] - 목적: 스튜디오 라이브 룸의 은은한 반사음만 추가
      • Decay: [ 1.2 s ] - 목적: 짧은 룸 잔향 시간

🎯 [권장 조절 순서 (Step-by-Step Tuning Order)]
   1. Jump 앰프의 Mid(7.0)와 Master(8.0)를 먼저 고정하여 기본 펀치감을 잡습니다.
   2. Skreamer의 Drive를 8.5로 올려 거친 퍼즈 입자감이 살아나는지 확인합니다.
   3. Skreamer의 Tone(4.0)과 Jump의 Treble(4.5)로 귀를 찌르는 모래알 소리를 다듬습니다.
   4. Noise Gate의 Threshold로 연주 중단 시 험 노이즈를 컷오프합니다.
================================================================================
```

---

## 2. 장비 2: Ableton Live 12 Lite 내장 이펙트

```text
================================================================================
🎛️ [SoundCraft 2단계: 사운드 구현 가이드] 에이블톤 내장 이펙트 퍼즈 기타 (Ableton Native Fuzz)
   타겟 장비: Ableton Live 12 Lite
================================================================================

💡 [대체 구현 전략 (Alternative Strategy)]
   • Ableton Live 12 Lite 내장 'Saturator'의 Sinoid Fold 커브 모드를 활용하면 전용 Fuzz 페달 없이도 순수 DSP 파형 왜곡을 통해 정통 실리콘 퍼즈의 지저분하고 꽉 찬 배음을 완벽히 모사할 수 있습니다. 뒤이어 Auto Filter(5.2kHz LP)로 캐비닛의 고역 롤오프를 에뮬레이션합니다.

🔌 [신호 흐름 및 이펙트 체인 (Signal Chain)]
   [Step 1] EQ Eight: Band 1 High Pass 85Hz, Band 4 Mid Peak +2.5dB
   [Step 2] Saturator: Drive +14.5dB, Curve: Sinoid Fold, Base -2.0dB, Output -9.5dB
   [Step 3] Auto Filter: Lowpass (12dB), Frequency 5.2kHz, Circuit Type: MS2
   [Step 4] Compressor: Ratio 3.5:1, Attack 18ms, Release 85ms
   [Step 5] Reverb: Decay 1.1s, Dry/Wet 14%
================================================================================
```

---

## 3. 장비 3: Kurzweil PC3 (하드웨어 워크스테이션)

```text
================================================================================
🎛️ [SoundCraft 2단계: 사운드 구현 가이드] 커즈와일 PC3 건반 퍼즈 기타 패치 (PC3 VAST Fuzz Guitar)
   타겟 장비: Kurzweil PC3 (Hardware Workstation)
================================================================================

💡 [대체 구현 전략 (Alternative Strategy)]
   • PC3의 내장 롬 기타 샘플(#169 Lead Guitar)에 KDFX Parametric Overdrive를 최대 드라이브로 걸고, 슬라이더 1~4번에 파라미터를 매핑하여 건반 연주자도 록 밴드의 거친 퍼즈 기타 파워코드를 생생하게 재현하도록 구성합니다.

🔌 [신호 흐름 및 이펙트 체인 (Signal Chain)]
   [Step 1] Program Selection: #169 Lead Guitar + VA1 Sawtooth Layer (-6dB)
   [Step 2] KDFX Distortion: Algorithm Parametric Overdrive, Drive 28dB, Treble Cut 4.8kHz
   [Step 3] Physical Sliders:
      • Slider 1 (Fuzz Drive): 105 (0~127)
      • Slider 2 (Tone Cut): 64 (0~127)
      • Slider 3 (Mid Punch): 90 (0~127)
      • Slider 4 (Reverb Mix): 20 (0~127)
================================================================================
```

---

## 4. 피드백 기반 미세 조정 (Tuning Feedback Test)

### 4.1 "소리가 너무 날카로워요 (too_harsh)" 적용 결과
- **Guitar Rig 7**:
  - Jump Treble: `4.5` → `3.2` (-1.3 감쇄)
  - Jump Presence: `4.0` → `2.5` (-1.5 감쇄)
  - Skreamer Tone: `4.0` → `3.0` (-1.0 감쇄)
- **적용 노트**: `🛠️ 피드백 적용: 고음역대 자극 완화 (Treble/Filter 컷오프 하향 조정 완료)`

### 4.2 "서스테인/배음이 부족해요 (lacks_sustain)" 적용 결과
- **Ableton Live 12 Lite**:
  - Saturator Drive: `+14.5dB` → `+18.0dB` (+3.5dB 증폭)
  - Compressor Ratio: `3.5:1` → `5.0:1` (압축률 강화)
- **적용 노트**: `🛠️ 피드백 적용: 서스테인 및 배음 강화 (Drive/Gain 및 Compression 강화 완료)`
