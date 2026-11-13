import argparse
import sys
import json
from pathlib import Path

# 프로젝트 루트 경로 추가
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core.collector import MusicDataCollector
from app.core.analyzer import MusicAnalyzer
from app.core.models import MusicAnalysisResult
from app.core.gear_mapper import GearMapper, GearRecipe

def format_terminal_report(result: MusicAnalysisResult) -> str:
    """분석 결과를 가독성 높은 터미널 리포트 형식으로 출력"""
    lines = []
    lines.append("=" * 80)
    lines.append(f"🎵 [SoundCraft 음악 분석 리포트] {result.track_title} - {result.artist}")
    lines.append(f"   발매일: {result.release_year or '미상'} | 장르: {result.genre} | 분석엔진: {result.analyzer_provider}")
    lines.append("=" * 80)

    # 수집된 공식 팩트 요약
    lines.append("\n📌 [1. 수집된 공식 팩트 데이터 (출처 확인됨)]")
    if result.raw_facts_collected:
        for f in result.raw_facts_collected:
            lines.append(f"   • [{f['category'].upper()}] {f['field']}: {f['value']} (출처: {f['source']})")
    else:
        lines.append("   • 확인된 공식 데이터베이스 팩트 없음")

    # 5대 음악 분석 차원
    lines.append("\n🎹 [2. 5대 다차원 음악 분석 (사실 vs 추정 엄격 분리)]")
    
    sections = [
        ("1. 화성 (Harmony)", [
            ("조성 (Key)", result.harmony.key),
            ("코드 진행 (Progression)", result.harmony.progression),
            ("화성적 특징", result.harmony.characteristics),
        ]),
        ("2. 리듬 (Rhythm)", [
            ("템포 (BPM)", result.rhythm.bpm),
            ("박자 (Time Signature)", result.rhythm.time_signature),
            ("그루브 스타일", result.rhythm.groove_style),
        ]),
        ("3. 악기 구성 (Instruments)", [
            ("주요 악기", result.instruments.primary_instruments),
            ("레이어링 구조", result.instruments.layering),
            ("보컬 스타일", result.instruments.vocal_style),
        ]),
        ("4. 사운드 질감 (Sound Texture)", [
            ("톤 밸런스", result.sound.tonal_balance),
            ("새추레이션/디스토션", result.sound.saturation_distortion),
            ("공간계 (Reverb/Delay)", result.sound.spatial_reverb_delay),
        ]),
        ("5. 프로덕션 (Production)", [
            ("믹스 밸런스", result.production.mix_balance),
            ("프로듀서/엔지니어", result.production.producer_engineer),
            ("스튜디오 및 장비", result.production.recording_gear_studio),
        ]),
    ]

    for sec_name, items in sections:
        lines.append(f"\n   [{sec_name}]")
        for label, item in items:
            status_badge = f"[{item.status.value}]"
            source_info = f" (출처: {item.source})" if item.source else ""
            lines.append(f"     • {label}: {status_badge} {item.content} (신뢰도: {item.confidence}){source_info}")
            if item.details:
                lines.append(f"       └ 세부: {item.details}")

    # 대표 사운드
    lines.append("\n🎸 [3. 대표 사운드 분석 (Key Sounds)]")
    if result.key_sounds:
        for idx, ks in enumerate(result.key_sounds, 1):
            verified_str = "공식 크레딧 확인됨" if ks.is_verified else "청각적/장르적 추정"
            lines.append(f"\n   {idx}. {ks.name} ({ks.instrument_type}) - [{verified_str}]")
            lines.append(f"      - 믹스 내 역할: {ks.role_in_mix}")
            lines.append(f"      - 음색/질감: {ks.tonal_characteristics}")
            lines.append(f"      - 연주 기법: {ks.playing_technique}")
            lines.append(f"      - 적용된 핵심 이펙트: {', '.join(ks.effects_applied)}")
    else:
        lines.append("   • 대표 사운드 식별 항목 없음")

    lines.append("\n" + "=" * 80)
    return "\n".join(lines)

def format_gear_recipe_report(recipe: GearRecipe) -> str:
    """장비별 사운드 구현 레시피를 터미널 리포트 형식으로 출력"""
    lines = []
    lines.append("=" * 80)
    lines.append(f"🎛️ [SoundCraft 2단계: 사운드 구현 가이드] {recipe.sound_name}")
    lines.append(f"   타겟 장비: {recipe.target_gear}")
    lines.append("=" * 80)

    lines.append(f"\n📜 [원곡 실제 장비 레퍼런스]\n   • {recipe.original_gear_reference}")
    lines.append(f"\n💡 [대체 구현 전략 (Alternative Strategy)]\n   • {recipe.alternative_strategy}")

    if recipe.adjustment_notes:
        lines.append("\n⚙️ [피드백 적용 내역]")
        for note in recipe.adjustment_notes:
            lines.append(f"   {note}")

    lines.append("\n🔌 [신호 흐름 및 이펙트 체인 (Signal Chain)]")
    for block in recipe.signal_chain:
        lines.append(f"\n   [Step {block.order}] {block.module_name} ({block.module_type})")
        for p in block.parameters:
            lines.append(f"      • {p.name}: [ {p.value} {p.unit} ]")
            lines.append(f"        - 목적: {p.purpose}")
            lines.append(f"        - 조절팁: {p.tuning_tip}")

    lines.append("\n🎯 [권장 조절 순서 (Step-by-Step Tuning Order)]")
    for step in recipe.tuning_order:
        lines.append(f"   {step}")

    lines.append("\n" + "=" * 80)
    return "\n".join(lines)

def run_analysis(title: str, artist: str, api_key: str = None, provider: str = None) -> MusicAnalysisResult:
    collector = MusicDataCollector()
    print(f"\n🔍 '{title}' - '{artist}' 데이터 수집 중 (MusicBrainz & Wikipedia)...")
    ctx = collector.collect(title, artist)
    print(f"   ✓ 팩트 {len(ctx.facts)}건 수집 완료 / 출처: {', '.join(ctx.sources) if ctx.sources else '직접 검색'}")

    analyzer = MusicAnalyzer(api_key=api_key, provider=provider)
    print("🧠 음악 이론 및 프로덕션 분석 엔진 가동 중...")
    result = analyzer.analyze(ctx)
    print("   ✓ 분석 완료!")
    return result

def main():
    parser = argparse.ArgumentParser(description="SoundCraft CLI (음악 분석 및 사운드 구현)")
    parser.add_argument("--title", type=str, help="곡명")
    parser.add_argument("--artist", type=str, help="아티스트명")
    parser.add_argument("--provider", type=str, default="gemini", help="AI 제공자 (gemini, openai, anthropic)")
    parser.add_argument("--api-key", type=str, default=None, help="AI API 키")
    parser.add_argument("--recipe", type=str, choices=["fuzz"], help="사운드 구현 레시피 직접 조회 (예: fuzz)")
    parser.add_argument("--gear", type=str, default="guitar_rig", choices=["guitar_rig", "ableton", "kurzweil"], help="대상 장비 선택")
    parser.add_argument("--feedback", type=str, default=None, choices=["too_harsh", "too_muddy", "lacks_sustain", "too_dry"], help="사운드 수정 피드백 프리셋")
    parser.add_argument("--json", action="store_true", help="JSON 포맷으로 출력")

    args = parser.parse_args()

    # 사운드 구현 레시피 모드
    if args.recipe:
        mapper = GearMapper()
        recipe = mapper.generate_fuzz_recipe(args.gear)
        if args.feedback:
            recipe = mapper.apply_feedback_tuning(recipe, args.feedback)
        print(format_gear_recipe_report(recipe))
        return

    # 곡 분석 모드
    title = args.title
    artist = args.artist

    if not title or not artist:
        print("=== SoundCraft: AI 음악 분석 및 장비별 사운드 구현 CLI ===")
        print("1. 음악 검색 및 5대 분석")
        print("2. 퍼즈 기타 사운드 구현 레시피 확인")
        choice = input("원하는 모드를 선택하세요 (1 또는 2): ").strip()
        
        if choice == "2":
            print("\n장비를 선택하세요:")
            print("1. Guitar Rig 7 Player (무료 버전)")
            print("2. Ableton Live 12 Lite")
            print("3. Kurzweil PC3")
            g_choice = input("선택 (1~3, 기본값 1): ").strip()
            gear_map = {"1": "guitar_rig", "2": "ableton", "3": "kurzweil"}
            gear = gear_map.get(g_choice, "guitar_rig")
            
            mapper = GearMapper()
            recipe = mapper.generate_fuzz_recipe(gear)
            print(format_gear_recipe_report(recipe))
            
            # 피드백 테스트
            print("\n사운드 수정 피드백을 적용해보시겠습니까?")
            print("1. 소리가 너무 날카로워요 (too_harsh)")
            print("2. 저음이 뭉개져요 (too_muddy)")
            print("3. 서스테인/배음이 부족해요 (lacks_sustain)")
            print("4. 공간감이 부족해요 (too_dry)")
            print("5. 종료")
            fb_choice = input("선택 (1~5): ").strip()
            fb_map = {"1": "too_harsh", "2": "too_muddy", "3": "lacks_sustain", "4": "too_dry"}
            if fb_choice in fb_map:
                tuned_recipe = mapper.apply_feedback_tuning(recipe, fb_map[fb_choice])
                print("\n[수정된 레시피]")
                print(format_gear_recipe_report(tuned_recipe))
            return
        else:
            title = input("곡명을 입력하세요: ").strip()
            artist = input("아티스트명을 입력하세요: ").strip()

    if not title or not artist:
        print("오류: 곡명과 아티스트명을 모두 입력해야 합니다.")
        sys.exit(1)

    result = run_analysis(title, artist, api_key=args.api_key, provider=args.provider)

    if args.json:
        print(json.dumps(result.model_dump(), ensure_ascii=False, indent=2))
    else:
        print(format_terminal_report(result))

if __name__ == "__main__":
    main()
