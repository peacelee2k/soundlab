"""라이브러리 엑셀(.xlsx) 내보내기 (openpyxl).

시트 구성 (인수인계 문서 5단계 명세):
  1. 곡 개요 (Track Overview)
  2. 음악 분석 (Music Analysis)
  3. 사운드 레시피 (Sound Recipes) - AI 추천값 vs 사용자 수정값, 튜닝 팁 포함

텍스트 셀은 '=', '+', '-', '@'로 시작하면 수식으로 해석되지 않도록 문자열 타입으로 강제한다.
"""
import io
from typing import Any, Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.core.analysis_schema import to_v2

HEADER_FILL = PatternFill("solid", fgColor="1E293B")
HEADER_FONT = Font(bold=True, color="FFFFFF")
CHANGED_FILL = PatternFill("solid", fgColor="FEF3C7")
THIN = Side(style="thin", color="CBD5E1")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")

DIMENSIONS = [
    ("1. 화성 (Harmony)", "harmony", [("key", "조성 (Key)"), ("progression", "코드 진행"), ("characteristics", "화성 특징")]),
    ("2. 리듬 (Rhythm)", "rhythm", [("bpm", "템포 (BPM)"), ("time_signature", "박자"), ("groove_style", "그루브 스타일")]),
    ("3. 악기 구성 (Instruments)", "instruments", [("primary_instruments", "주요 악기군"), ("layering", "레이어링 구조"), ("vocal_style", "보컬 스타일")]),
    ("4. 사운드 질감 (Sound Texture)", "sound", [("tonal_balance", "톤 밸런스"), ("saturation_distortion", "디스토션/새추레이션"), ("spatial_reverb_delay", "공간계 (Reverb/Delay)")]),
    ("5. 프로덕션 (Production)", "production", [("mix_balance", "믹스 밸런스"), ("producer_engineer", "프로듀서/엔지니어"), ("recording_gear_studio", "스튜디오 및 장비")]),
]


def _write_row(ws, row: int, values: List[Any], text_cols_safe: bool = True) -> None:
    for col, val in enumerate(values, start=1):
        cell = ws.cell(row=row, column=col)
        if val is None:
            val = ""
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            cell.value = val
        else:
            cell.value = str(val)
            if text_cols_safe and str(val)[:1] in ("=", "+", "-", "@"):
                cell.data_type = "s"  # 수식 해석 방지
        cell.alignment = WRAP
        cell.border = BORDER


def _write_header(ws, headers: List[str]) -> None:
    for col, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.freeze_panes = "A2"


def _set_widths(ws, widths: List[int]) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _sheet_overview(wb: Workbook, tracks: List[Dict[str, Any]]) -> None:
    ws = wb.active
    ws.title = "곡 개요 (Track Overview)"
    headers = ["곡명", "아티스트", "발매연도", "장르", "저장된 사운드 수", "곡 메모", "최초 저장", "최종 수정"]
    _write_header(ws, headers)
    for r, t in enumerate(tracks, start=2):
        a = t["analysis"]
        _write_row(ws, r, [
            t["title"], t["artist"], a.get("release_year") or "",
            a.get("genre") or "", len(t["recipes"]), t.get("memo", ""),
            t["created_at"], t["updated_at"],
        ])
    _set_widths(ws, [30, 22, 12, 18, 16, 36, 20, 20])


def _sheet_analysis(wb: Workbook, tracks: List[Dict[str, Any]]) -> None:
    ws = wb.create_sheet("음악 분석 (Music Analysis)")
    headers = ["곡명", "아티스트", "차원", "항목", "검증 상태", "분석 내용", "세부 설명", "출처", "신뢰도"]
    _write_header(ws, headers)
    r = 2
    for t in tracks:
        # 저장된 분석은 v1 또는 v2. 둘 다 v2 sections 로 맞춰서 쓴다 (빈 항목은 행으로 만들지 않음)
        a = to_v2(t["analysis"])
        for sec in a.get("sections", []):
            for it in sec.get("items", []):
                if not it.get("content"):
                    continue
                sources = ", ".join(s.get("title", "") for s in it.get("sources", []) if s.get("title"))
                _write_row(ws, r, [
                    t["title"], t["artist"], sec.get("title", ""), it.get("label", ""),
                    it.get("status", ""), it.get("content", ""),
                    it.get("details") or "", sources, it.get("confidence", ""),
                ])
                r += 1
    _set_widths(ws, [28, 20, 28, 22, 14, 60, 50, 36, 12])


def _sheet_recipes(wb: Workbook, tracks: List[Dict[str, Any]]) -> None:
    ws = wb.create_sheet("사운드 레시피 (Sound Recipes)")
    headers = [
        "곡명", "사운드명", "장비", "신호 순서", "모듈명", "파라미터",
        "단위", "AI 추천값", "사용자 수정값", "수정 여부", "설정 목적", "튜닝 팁", "사운드 메모",
    ]
    _write_header(ws, headers)
    r = 2
    for t in tracks:
        for rec in t["recipes"]:
            ai = rec["ai_recipe"]
            overrides = {(o["module_order"], o["param_name"]): o for o in rec["overrides"]}
            for block in ai["signal_chain"]:
                for p in block["parameters"]:
                    ov = overrides.get((block["order"], p["name"]))
                    user_val = ov["user_value"] if ov else p["value"]
                    changed = "수정됨" if ov else "AI 추천값"
                    _write_row(ws, r, [
                        t["title"], rec["sound_name"], rec["target_gear"],
                        block["order"], block["module_name"], p["name"],
                        p.get("unit", ""), p["value"], user_val, changed,
                        p.get("purpose", ""), p.get("tuning_tip", ""), rec.get("memo", ""),
                    ])
                    if ov:
                        for col in range(1, len(headers) + 1):
                            ws.cell(row=r, column=col).fill = CHANGED_FILL
                    r += 1
    _set_widths(ws, [28, 40, 30, 10, 28, 24, 10, 14, 14, 12, 50, 50, 30])


def build_library_workbook(tracks: List[Dict[str, Any]]) -> bytes:
    """트랙 목록(get_track 결과)을 3시트 엑셀 바이트로 변환한다."""
    wb = Workbook()
    _sheet_overview(wb, tracks)
    _sheet_analysis(wb, tracks)
    _sheet_recipes(wb, tracks)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
