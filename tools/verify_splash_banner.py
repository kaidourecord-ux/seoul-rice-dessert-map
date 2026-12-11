#!/usr/bin/env python3
"""스플래시(1번 사진) · 상단 포토 배너(3번 사진) 검증 (로컬/라이브 공용)

확인 항목
- 첫 진입에 스플래시가 뜨고(사진 cover), 1.5초 뒤 사라지며 지도 화면이 보이는지
- 헤더 배너 사진이 cover로 깔리고, 헤더 높이·지도 위치가 탐색에 무리 없는지
- 콘솔 오류 0건(로컬은 네이버 지도 401 1건이 정상), 가로 넘침 0
- 탭하면 즉시 닫히는지 / 뒤로가기(back_forward)에서는 뜨지 않는지

사용 예:
  LD_LIBRARY_PATH=/workspace/tmp/root/usr/lib/x86_64-linux-gnu:/workspace/tmp/root/lib/x86_64-linux-gnu \
    python3 tools/verify_splash_banner.py http://127.0.0.1:8765/index.html shots/splash-banner-local local
"""
import json
import sys
from pathlib import Path
from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/index.html"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots/splash-banner-local")
TAG = sys.argv[3] if len(sys.argv) > 3 else "local"
OUT.mkdir(parents=True, exist_ok=True)

PHONE = {"width": 390, "height": 844}
DESK = {"width": 1280, "height": 900}
UA_MOBILE = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

STATE_JS = """() => {
  const splash = document.getElementById('splash');
  const hdr = document.querySelector('header.hero-banner');
  const hb = hdr ? hdr.getBoundingClientRect() : null;
  const mb = document.getElementById('mapViewport').getBoundingClientRect();
  const sp = splash ? splash.querySelector('.splash-photo') : null;
  const cs = hdr ? getComputedStyle(hdr) : null;
  return {
    splashPresent: !!splash,
    splashOpacity: splash ? getComputedStyle(splash).opacity : null,
    splashImg: sp ? { natural: sp.naturalWidth + 'x' + sp.naturalHeight,
                      current: sp.currentSrc.split('/').pop(),
                      objectFit: getComputedStyle(sp).objectFit } : null,
    headerClass: hdr ? hdr.className : null,
    headerTop: hb ? Math.round(hb.top) : null,
    headerHeight: hb ? Math.round(hb.height) : null,
    bannerImage: cs ? cs.backgroundImage.slice(0, 120) : null,
    bannerSize: cs ? cs.backgroundSize : null,
    titleColor: hdr ? getComputedStyle(hdr.querySelector('h1')).color : null,
    titleFont: hdr ? getComputedStyle(hdr.querySelector('h1')).fontFamily : null,
    mapTop: Math.round(mb.top),
    mapHeight: Math.round(mb.height),
    docScrollW: document.documentElement.scrollWidth,
    winW: window.innerWidth,
    total: document.getElementById('totalCount').textContent,
    theme: document.documentElement.getAttribute('data-theme'),
    bodyLocked: document.documentElement.classList.contains('splash-lock'),
  };
}"""


async def open_page(browser, vp, theme, mobile):
    ctx = await browser.new_context(
        viewport=vp, device_scale_factor=2, is_mobile=mobile, has_touch=mobile,
        user_agent=UA_MOBILE if mobile else None,
    )
    page = await ctx.new_page()
    await page.add_init_script(
        "try{localStorage.setItem('rice_theme_v1','%s');}catch(e){}" % theme
    )
    logs = []
    page.on("console", lambda m: logs.append((m.type, m.text)))
    page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))
    return ctx, page, logs


async def main():
    report = {"tag": TAG, "url": BASE, "checks": {}}
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()

        for label, vp, theme, mobile in [
            ("phone-light", PHONE, "light", True),
            ("phone-dark", PHONE, "dark", True),
            ("desktop-light", DESK, "light", False),
        ]:
            ctx, page, logs = await open_page(browser, vp, theme, mobile)
            await page.goto(BASE, wait_until="commit")
            # 스플래시가 떠 있는 순간 — 사진이 준비된 뒤에 잡습니다.
            shot_splash = OUT / f"{TAG}-{label}-0-splash.png"
            captured = False
            for _ in range(80):
                state = await page.evaluate(
                    "() => { const s = document.getElementById('splash');"
                    "return s ? (s.classList.contains('is-photo-ready') ? 'ready' : 'wait') : 'gone'; }")
                if state == "ready":
                    await page.wait_for_timeout(240)
                    await page.screenshot(path=str(shot_splash))
                    captured = True
                    break
                if state == "gone":
                    break
                await page.wait_for_timeout(50)
            during = await page.evaluate(STATE_JS)
            # 스플래시가 사라진 뒤
            for _ in range(80):
                alive = await page.evaluate("() => !!document.getElementById('splash')")
                if not alive:
                    break
                await page.wait_for_timeout(100)
            await page.wait_for_timeout(3200)
            shot_main = OUT / f"{TAG}-{label}-1-banner.png"
            await page.screenshot(path=str(shot_main))
            after = await page.evaluate(STATE_JS)
            errs = [l for l in logs if l[0] in ("error", "pageerror")]
            warns = [l for l in logs if l[0] == "warning"]
            report["checks"][label] = {
                "splash_captured": captured,
                "splash_during": during,
                "after": after,
                "console_errors": errs,
                "console_warnings": warns,
                "overflow_x": after["docScrollW"] > after["winW"],
            }
            await ctx.close()

        # 탭하면 즉시 닫히는지 + 뒤로가기에서는 안 뜨는지 (폰 라이트)
        ctx, page, logs = await open_page(browser, PHONE, "light", True)
        await page.goto(BASE, wait_until="domcontentloaded")
        await page.wait_for_timeout(300)
        tap = await page.evaluate("() => !!document.getElementById('splash')")
        await page.mouse.click(195, 300)
        await page.wait_for_timeout(250)
        tap_gone = await page.evaluate("() => !document.getElementById('splash')")
        # 뒤로가기: 다른 페이지로 이동 후 back
        await page.goto("about:blank")
        await page.go_back(wait_until="domcontentloaded")
        await page.wait_for_timeout(600)
        back_splash = await page.evaluate(
            "() => !!document.getElementById('splash') || document.documentElement.classList.contains('splash-lock')")
        report["checks"]["interaction"] = {
            "splash_before_tap": tap,
            "splash_gone_after_tap": tap_gone,
            "splash_on_back": back_splash,
        }
        await page.screenshot(path=str(OUT / f"{TAG}-phone-light-2-after-tap.png"))
        await ctx.close()
        await browser.close()

    (OUT / f"{TAG}-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
