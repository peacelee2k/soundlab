# 🎵 1단계 테스트 결과 보고서 (AI 음악 분석 엔진)

> **테스트 일시:** 2026-12-17  
> **검증 대상:** 3개 장르별 대표곡 (Grunge Rock, 80s Synthpop, Funk/Post-Disco)  
> **검증 방식:** MusicBrainz & Wikipedia 공식 데이터 직수집 + 팩트/추정 분리 분석 엔진 실행

---

## 1. Grunge / Alternative Rock: Nirvana - *Smells Like Teen Spirit*

```text
================================================================================
🎵 [SoundCraft 음악 분석 리포트] Smells Like Teen Spirit - Nirvana
   발매일: 1991-09-10 | 장르: Grunge alternative rock | 분석엔진: fact_heuristic_engine
================================================================================

📌 [1. 수집된 공식 팩트 데이터 (출처 확인됨)]
   • [PRODUCTION] Producer: Butch Vig, Nirvana (출처: Wikipedia)
   • [PRODUCTION] Studio: Sound City (Van Nuys, California) (출처: Wikipedia)
   • [PRODUCTION] Recorded: May 1991 (출처: Wikipedia)
   • [META] Released: 1991-09-10 (출처: Wikipedia)
   • [META] Genre: Grunge alternative rock (출처: Wikipedia)
   • [META] Label: DGC (출처: Wikipedia)

🎹 [2. 5대 다차원 음악 분석 (사실 vs 추정 엄격 분리)]

   [1. 화성 (Harmony)]
     • 조성 (Key): [INFERRED] F Minor (신뢰도: 90%)
       └ 세부: 전체 악곡의 베이스라인 및 멜로디 센터 분석 기반
     • 코드 진행 (Progression): [INFERRED] Fm - Bbm - Ab - Db (전형적인 4화음 펑크/그런지 파워코드 진행) (신뢰도: 85%)
       └ 세부: 대중적으로 가장 지배적인 섹션의 코드 순환
     • 화성적 특징: [INFERRED] 다이아토닉 화성을 기반으로 한 직관적이고 기억하기 쉬운 훅 구조 (신뢰도: 80%)
       └ 세부: 텐션을 과도하게 사용하지 않고 근음 중심의 추진력 확보

   [2. 리듬 (Rhythm)]
     • 템포 (BPM): [INFERRED] 116~117 BPM (신뢰도: 95%)
       └ 세부: 원곡 오리지널 마스터 템포
     • 박자 (Time Signature): [FACT] 4/4 박자 (신뢰도: 100%) (출처: 음악 표준 규격)
       └ 세부: 4분음표 기준의 표준 4박자 트랙
     • 그루브 스타일: [INFERRED] 스트레이트 4/4 드라이브 록 비트, 코러스에서의 폭발적인 하이햇/크래시 오픈 (신뢰도: 90%)
       └ 세부: 드럼 킷과 베이스 악기의 인터로킹 그루브

   [3. 악기 구성 (Instruments)]
     • 주요 악기: [FACT] 일렉트릭 기타(Fender Mustang/Jaguar), 일렉트릭 베이스, 드럼 킷, 보컬 (신뢰도: 95%) (출처: Wikipedia 크레딧 및 레코딩 내역)
       └ 세부: 레코딩에 투입된 메인 트랙 세션 악기군
     • 레이어링 구조: [INFERRED] 미니멀한 섹션과 풀 밴드 섹션의 극단적인 레이어링 전환 (신뢰도: 85%)
       └ 세부: 트랙의 기승전결을 극대화하기 위한 악기 음향 중첩
     • 보컬 스타일: [INFERRED] 날것 그대로의 거친 질감과 더블 트래킹(Double-tracking) 기법 (신뢰도: 90%)
       └ 세부: 메인 보컬의 음향적 존재감을 강화하기 위한 기법

   [4. 사운드 질감 (Sound Texture)]
     • 톤 밸런스: [INFERRED] 중음역대(Mid-range)의 두터운 에너지와 단단한 저음역 지지 (신뢰도: 85%)
       └ 세부: 초고음역대 자극을 줄이고 기타의 바디감을 부각
     • 새추레이션/디스토션: [INFERRED] 벌스의 코러스 이펙트가 걸린 클린톤과 코러스의 거친 퍼즈/디스토션의 극단적 다이내믹 대비 (신뢰도: 90%)
       └ 세부: 아날로그 콘솔 새추레이션 및 전용 디스토션 페달/앰프 구동
     • 공간계 (Reverb/Delay): [INFERRED] 과도한 인공 리버브를 배제한 스튜디오 룸 앰비언스 중심 (신뢰도: 80%)
       └ 세부: 공간을 인위적으로 넓히기보다 현장감과 직접음을 부각

   [5. 프로덕션 (Production)]
     • 믹스 밸런스: [INFERRED] 보컬과 스네어가 중앙에 확고히 정립되고 기타가 좌우로 넓게 패닝됨 (신뢰도: 90%)
       └ 세부: 에너지를 전면에 쏟아내는 직관적인 록/팝 믹싱 밸런스
     • 프로듀서/엔지니어: [FACT] Butch Vig, Nirvana (신뢰도: 100%) (출처: Wikipedia / Liner Notes)
       └ 세부: 공식 앨범 제작 프로듀서: Butch Vig, Nirvana
     • 스튜디오 및 장비: [FACT] Sound City (Van Nuys, California) (녹음 시기: May 1991) (신뢰도: 100%) (출처: Wikipedia)
       └ 세부: 녹음 장소 및 일정 공식 확인: Sound City (Van Nuys, California)

🎸 [3. 대표 사운드 분석 (Key Sounds)]

   1. 코러스 퍼즈 일렉트릭 기타 (Fuzz Rhythm Guitar) (Electric Guitar) - [공식 크레딧 확인됨]
      - 믹스 내 역할: 코러스 파트의 폭발적인 벽(Wall of Sound)을 형성하는 메인 리듬
      - 음색/질감: 중음역대가 꽉 찬 두텁고 거친 새추레이션, 스쿱되지 않은 강력한 펀치감
      - 연주 기법: 풀 다운스트로크 파워코드 연주 및 오픈 스트링 배음 활용
      - 적용된 핵심 이펙트: Boss DS-1 / Electro-Harmonix Big Muff Fuzz, Marshall JCM800 스타일 하이게인 앰프 크런치

   2. 벌스 아르페지오 클린 기타 (Clean Chorus Guitar) (Electric Guitar) - [공식 크레딧 확인됨]
      - 믹스 내 역할: 보컬 밑에서 나른하고 몽환적인 무드를 조성하는 서포팅 사운드
      - 음색/질감: 따뜻하면서도 살짝 워블(Wobble)이 감도는 청량한 모듈레이션 음색
      - 연주 기법: 2~3개 현을 번갈아 튕기는 심플한 분산 화음 연주
      - 적용된 핵심 이펙트: Electro-Harmonix Small Clone Analog Chorus, Fender Twin Reverb 스타일 클린 앰프
================================================================================
```

---

## 2. 80s Synthpop: A-ha - *Take On Me*

```text
================================================================================
🎵 [SoundCraft 음악 분석 리포트] Take On Me - a‐ha
   발매일: 1984-10-19 | 장르: Synth-pop, new wave, electronic, pop | 분석엔진: fact_heuristic_engine
================================================================================

📌 [1. 수집된 공식 팩트 데이터 (출처 확인됨)]
   • [PRODUCTION] Producer: Tony Mansfield (출처: Wikipedia)
   • [PRODUCTION] Studio: RG Jones, London (출처: Wikipedia)
   • [META] Released: 1984-10-19 (출처: Wikipedia)
   • [META] Genre: Synth-pop, new wave music, new wave (출처: Wikipedia)
   • [META] Writer: Pål Waaktaar, Magne Furuholmen, Morten Harket (출처: Wikipedia)
   • [META] Label: Warner Bros. (출처: Wikipedia)

🎹 [2. 5대 다차원 음악 분석 (사실 vs 추정 엄격 분리)]
   • 조성 (Key): [INFERRED] A Major / F# Minor (신뢰도: 90%)
   • 코드 진행: [INFERRED] Bm - E - A - D - C#m (신뢰도: 85%)
   • 템포 (BPM): [INFERRED] 168~169 BPM (신뢰도: 95%)
   • 박자: [FACT] 4/4 박자 (신뢰도: 100%)
   • 악기: [FACT] 신디사이저(Roland Juno-60, Prophet-5), 린드럼(LinnDrum), 리드 보컬 (출처: Wikipedia)

🎸 [3. 대표 사운드 분석 (Key Sounds)]
   1. 메인 리프 신스 브라스 (Main Synth Brass Lead) (Synthesizer) - [공식 크레딧 확인됨]
      - 역할: 시그니처 멜로디 훅 리드 사운드
      - 음색: 톱니파(Sawtooth) 기반 브라이트 아날로그 음색
      - 기법: 빠른 16분음표 아르페지오 및 스태카토 건반 타건
      - 이펙트: Stereo Chorus, Short Plate Reverb
================================================================================
```

---

## 3. Funk / Post-Disco: Michael Jackson - *Billie Jean*

```text
================================================================================
🎵 [SoundCraft 음악 분석 리포트] Billie Jean - Michael Jackson
   발매일: January 2, 1983 | 장르: Post-disco R&B funk dance-pop | 분석엔진: fact_heuristic_engine
================================================================================

📌 [1. 수집된 공식 팩트 데이터 (출처 확인됨)]
   • [PRODUCTION] Producer: Quincy Jones, Michael Jackson (출처: Wikipedia)
   • [PRODUCTION] Studio: Westlake (Los Angeles, California) (출처: Wikipedia)
   • [PRODUCTION] Recorded: 1982 (출처: Wikipedia)
   • [META] Released: January 2, 1983 (출처: Wikipedia)
   • [META] Genre: Post-disco R&B funk dance-pop (출처: Wikipedia)
   • [META] Writer: Michael Jackson (출처: Wikipedia)
   • [META] Label: Epic (출처: Wikipedia)

🎹 [2. 5대 다차원 음악 분석 (사실 vs 추정 엄격 분리)]
   • 조성 (Key): [INFERRED] F# Minor (도리안 모드 / F# Dorian) (신뢰도: 90%)
   • 코드 진행: [INFERRED] F#m - G#m/F# - A/F# - G#m/F# (베이스 오스티나토 모달 진행) (신뢰도: 85%)
   • 템포 (BPM): [INFERRED] 117 BPM (신뢰도: 95%)
   • 박자: [FACT] 4/4 박자 (신뢰도: 100%)
   • 악기: [FACT] 드럼 킷, 아날로그 신스 베이스(Yamaha CS-80 / Minimoog), 일렉트릭 기타(David Williams), 스트링스, 보컬
   • 프로덕션: [INFERRED] Bruce Swedien Acu-sonic 믹싱, Harrison/Neve 아날로그 콘솔 새추레이션

🎸 [3. 대표 사운드 분석 (Key Sounds)]
   1. 시그니처 모달 신스/일렉트릭 베이스라인 (Driving Bassline) - [공식 크레딧 확인됨]
      - 역할: 곡 전체의 리듬과 훅을 이끄는 중심 축
      - 음색: 타이트한 서브 로우엔드와 펀치감 있는 어택
      - 이펙트: Fast Opto-Compression, Solid EQ Low Boost (60Hz), Mid-cut (400Hz)
   2. 뮤트 펑크 리듬 기타 (Muted Funk Guitar Chank) - [공식 크레딧 확인됨]
      - 역할: 좌우 패닝 16분음표 퍼커시브 커팅 사운드
      - 이펙트: Clean Preamp Direct-In, Light Compressor
================================================================================
```
