# 🎛️ 지원 장비 기능 상세 명세서 (Gear Specifications & Whitelist)

> **문서 버전:** 1.0.0  
> **최종 수정일:** 2026-11-13  
> **용도:** SoundCraft 사운드 구현 도우미 엔진이 없는 기능을 임의로 추천(Hallucination)하지 않도록 규정하는 엄격한 화이트리스트

---

## 1. Native Instruments Guitar Rig 7 Player (무료 버전)

Komplete Start에 포함된 무료 버전으로, 상위 Pro 버전에만 있는 앰프(AC Box, Bass Pro, Van 51 등) 및 페달(Big Fuzz, Demon Distortion 등)은 **사용할 수 없습니다.**

### 1.1 사용 가능한 앰프 & 캐비닛 (Amps & Cabinets)
| 모듈명 | 모델링 대상 | 지원 파라미터 (값 범위) | 특징 및 용도 |
| :--- | :--- | :--- | :--- |
| **Jump** | Marshall JCM800 헤드 | - Pre-Amp / Gain (0~10)<br>- Master Volume (0~10)<br>- Bass (0~10)<br>- Mid (0~10)<br>- Treble (0~10)<br>- Presence (0~10)<br>- Bright / Normal 스위치 | 브리티시 하이게인 및 크런치 사운드의 표준. 게인을 올리면 특유의 거친 오버드라이브 형성. |
| **Matched Cabinet** | Marshall 4x12 캐비닛 | - Bass (0~10)<br>- Treble (0~10)<br>- Air (0~100%) | Jump 앰프와 1:1 매칭되는 캐비닛 IR. Air 노브로 마이크 룸 앰비언스 조절. |

### 1.2 사용 가능한 디스토션 / 오버드라이브
| 모듈명 | 모델링 대상 | 지원 파라미터 | Fuzz 톤 생성 전략 |
| :--- | :--- | :--- | :--- |
| **Skreamer** | Ibanez TS-9 Tube Screamer | - Drive (0~10)<br>- Tone (0~10)<br>- Bass (0~10)<br>- Volume (0~10) | GR7 Player 무료 버전에는 전용 Fuzz 페달이 없으므로, Skreamer의 Drive를 8~10으로 높여 Jump 앰프의 Pre-Amp를 강하게 밀어붙여(Boost) 두터운 퍼즈 질감을 합성합니다. |

### 1.3 사용 가능한 모듈레이션 / 공간계 / EQ
- **Solid EQ**: 4밴드 파라메트릭 EQ (Low Bell/Shelf, Low-Mid, High-Mid, High Bell/Shelf)
- **Delay Man**: 아날로그 버킷 브리게이드(BBD) 딜레이 (Electro-Harmonix Memory Man 에뮬레이션)
- **Studio Reverb**: 룸/홀 자연스러운 잔향 리버브
- **Chorus/Flanger**: 스테레오 모듈레이션 효과
- **Noise Gate**: 하이게인 연주 시 험 노이즈 컷오프

---

## 2. Ableton Live 12 Lite

트랙 수 제한(최대 8 오디오/MIDI 트랙)이 있으며, Suite 전용 장치(Amp, Cabinet, Pedal, Echo, Wavetable 등)는 **제외**하고 Lite 내장 장치만 사용합니다.

### 2.1 내장 인스트루먼트 (Instruments)
- **Drift**: 감산 합성 및 아날로그 모델링 신스 (기타 신스 / 아날로그 신스 패치에 최적)
- **Simpler**: 클래식 샘플러 (원샷, 슬라이스, 워핑 모드)
- **Impulse & Drum Rack**: 드럼 킷

### 2.2 핵심 오디오 이펙트 (Audio Effects)
| 장치명 (Device) | 핵심 파라미터 | Fuzz 기타 구현 역할 |
| :--- | :--- | :--- |
| **Saturator** | - Drive (0~36 dB)<br>- Curve Type: **Analog Clip** / **Soft Sine** / **Sinoid Fold**<br>- Base / Freq / Width<br>- Output / Dry-Wet | **[핵심 Fuzz 소스]** Sinoid Fold나 Analog Clip 모드를 선택하고 Drive를 +12~18dB 올리면 전형적인 실리콘/게르마늄 퍼즈의 거친 클리핑 파형 재현 가능. |
| **Auto Filter** | - Type: Lowpass, Highpass, Bandpass<br>- Circuit Type: Clean, OSR, MS2, SMP, PRD<br>- Drive (0~24 dB)<br>- Frequency / Resonance | 캐비닛의 고음역 롤오프를 에뮬레이션하기 위해 Lowpass 5.5kHz 컷오프 세팅. MS2 모드로 따뜻한 배음 추가. |
| **EQ Eight** | - Band 1~8 (HP, LP, Bell, Notch)<br>- Frequency, Gain, Q factor | 80Hz 이하 불필요한 저음 럼블 컷(HPF), 3.5kHz 거친 치찰음 디핑. |
| **Compressor** | - Threshold, Ratio, Attack, Release, Makeup | 서스테인을 길게 유지하고 기타 어택 펀치감 조절. |
| **Chorus-Ensemble** | - Rate, Amount, Warmth | 벌스 파트 특유의 너바나 스타일 스몰클론(Small Clone) 코러스 워블 재현. |
| **Delay / Reverb** | - Time, Feedback, Dry/Wet, Decay, Size | 공간감 부여. |

---

## 3. Kurzweil PC3 (하드웨어 신시사이저 / 워크스테이션)

V.A.S.T. 가변 아키텍처 신시사이징과 KDFX 이펙트 프로세서를 탑재한 하드웨어 건반입니다.

### 3.1 추천 기본 프로그램 (Base Programs)
- **Program #169 "Lead Guitar"** / **#174 "Power Chords"**: 기본 왜곡 기타 PCM 롬 샘플
- **VA1 Virtual Analog (Program #980대)**: Saw/Square 오실레이터를 필터 오버드라이브로 변조하여 신스 기타/퍼즈 리드 사운드 구현

### 3.2 KDFX 이펙터 체인 파라미터
- **Distortion Algorithm**: `Parametric Overdrive` 또는 `Subtle/Hard Dist`
  - Drive: 20~35 dB
  - Tone/Treble Cut: 4.5 kHz
  - Cabinet Simulator: `4x12 Slanted Cab`
- **물리 슬라이더 매핑 (Sliders 1~9)**:
  - Slider 1: Fuzz Drive / Gain
  - Slider 2: Tone / Treble Brightness
  - Slider 3: Mid Punch (800Hz)
  - Slider 4: Chorus / Reverb Wet Mix
  - Mod Wheel: 피치 비브라토 및 필터 스윕
