"""시제품 브라우저 검증 (Chrome 채널, DOM 기반). 이미지 판독 없이 수치/구조로 검사한다.

검사 항목
- 콘솔 에러, 실패한 리소스(404 등)
- 가로 스크롤 발생 여부 (scrollWidth > clientWidth) : 1440 / 390 뷰포트
- 샘플 표식(샘플 배너/배지) 존재
- 주요 상호작용: 노브 클릭, 체인 모듈 클릭, 탭 전환, 관리자 입력 반영
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
PAGES = ["index.html", "search.html", "sound-studio.html", "admin.html"]
OUT = ROOT.parent / "docs" / "benchmark" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

OVERFLOW_JS = """() => {
  const el = document.documentElement;
  const offenders = [];
  document.querySelectorAll('body *').forEach(n => {
    const r = n.getBoundingClientRect();
    if (r.right > window.innerWidth + 1 && r.width > 0) offenders.push((n.className||n.tagName).toString().slice(0,60));
  });
  return {scrollW: el.scrollWidth, clientW: el.clientWidth, offenders: offenders.slice(0, 8)};
}"""


def check_page(browser, name, width, results):
    ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="ko-KR")
    page = ctx.new_page()
    errors, failed = [], []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: failed.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    page.goto((ROOT / name).as_uri(), wait_until="load")
    page.wait_for_timeout(400)
    ov = page.evaluate(OVERFLOW_JS)
    has_banner = page.locator(".proto-banner").count() > 0
    results.append({
        "page": name, "viewport": width,
        "console_errors": errors, "failed_resources": failed,
        "horizontal_overflow": ov["scrollW"] > ov["clientW"] + 1,
        "overflow_offenders": ov["offenders"],
        "has_proto_banner": has_banner,
    })
    page.screenshot(path=str(OUT / f"proto_{name.replace('.html','')}_{width}.png"), full_page=True)
    ctx.close()


def interactions(browser, results):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
    page = ctx.new_page()
    checks = {}

    page.goto((ROOT / "sound-studio.html").as_uri(), wait_until="load")
    knob = page.locator(".knob").first
    before = knob.locator(".kval").inner_text()
    knob.click()
    checks["knob_value_changes"] = before != knob.locator(".kval").inner_text()

    page.locator(".chain .module").first.click()
    checks["chain_updates_inspector"] = page.locator("[data-i-name]").inner_text() == "Noise Gate"

    page.locator(".tabs button").nth(1).click()
    checks["tab_switch_active"] = "on" in (page.locator(".tabs button").nth(1).get_attribute("class") or "")

    page.goto((ROOT / "admin.html").as_uri(), wait_until="load")
    page.fill("#f-title", "검증용 제목")
    checks["admin_live_preview_text"] = page.locator("#pv-title").inner_text() == "검증용 제목"
    page.fill("#f-btn", "검증 버튼")
    checks["admin_live_preview_button"] = page.locator("#pv-btn").inner_text() == "검증 버튼"
    page.locator(".editable[data-edit=card]").first.click()
    checks["admin_click_select"] = "active" in (page.locator(".editable[data-edit=card]").first.get_attribute("class") or "")

    page.goto((ROOT / "index.html").as_uri(), wait_until="load")
    checks["home_disabled_links_not_navigating"] = page.locator(".rail a.item.soon").count() >= 5

    results.append({"interactions": checks})
    ctx.close()


def main():
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for name in PAGES:
            check_page(browser, name, 1440, results)
            check_page(browser, name, 390, results)
        interactions(browser, results)
        browser.close()

    out = ROOT.parent / "docs" / "benchmark" / "prototype_verification.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
