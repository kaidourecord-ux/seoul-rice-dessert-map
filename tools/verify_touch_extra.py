#!/usr/bin/env python3
"""한 손가락 스크롤·두 손가락 조작 추가 검증
 - 두 손가락 제스처 뒤에도 한 손가락 스크롤이 계속 되는지 (드래그 잠금이 남지 않는지)
 - 핀 위에서 시작한 한 손가락 스와이프도 페이지 스크롤(말풍선이 열리지 않음)
 - 모드 버튼·＋/－ 버튼을 실제 손가락 탭으로 눌러도 동작하는지
 - 데스크톱(터치 없음)에서는 마우스 드래그로 지도가 움직이는지
"""
import asyncio, json, sys
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

STATE = """() => {
  const nv = document.getElementById('naverMap'), lf = document.getElementById('map');
  const naver = nv && !nv.classList.contains('map-engine-hidden');
  const el = naver ? nv : lf;
  return {engine: naver ? 'naver' : 'leaflet', center: el.dataset.center || null, zoom: el.dataset.zoom || null,
          scrollY: Math.round(window.scrollY), popup: !!(document.querySelector('.ni-layout, .ni-card, .leaflet-popup')),
          mode: (Array.from(document.querySelectorAll('#mapModeSwitch .mode-btn')).find(b => b.classList.contains('on')) || {}).dataset.mode};
}"""


async def touch(cdp, pts, steps=12, dy=0.0, spread=0.0):
    def P(off, sp):
        o = []
        for i, (x, y) in enumerate(pts):
            yy = y + off - (sp if (sp and i == 1) else 0)
            o.append({"x": x, "y": yy, "id": i, "radiusX": 8, "radiusY": 8, "force": 1})
        return o
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": P(0, 0)})
    for s in range(1, steps + 1):
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": P(dy * s / steps, spread * s / steps)})
        await asyncio.sleep(0.03)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await asyncio.sleep(1.0)


async def tap(cdp, x, y):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
        {"x": x, "y": y, "id": 0, "radiusX": 5, "radiusY": 5, "force": 1}]})
    await asyncio.sleep(0.07)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await asyncio.sleep(1.4)


async def main():
    out = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        logs = []
        page.on("console", lambda m: logs.append((m.type, m.text[:200])))
        page.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:200])))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(60):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(2200)
        cdp = await ctx.new_cdp_session(page)

        rect = await page.evaluate("""() => { const b = document.getElementById('mapViewport').getBoundingClientRect();
          return {x: b.left + b.width / 2, y: b.top + b.height / 2}; }""")

        for mode in ["naver", "google", "osm"]:
            # 모드 버튼을 실제 탭으로
            btn = await page.evaluate("m => { const r = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"'+m+'\"]').getBoundingClientRect(); return {x: r.left + r.width/2, y: r.top + r.height/2}; }", mode)
            await tap(cdp, btn["x"], btn["y"])
            await page.wait_for_timeout(2200)
            st = await page.evaluate(STATE)
            rec = {"mode_after_tab_tap": st["mode"]}

            # 두 손가락 핀치 → 손 뗀 뒤 한 손가락 스와이프
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(300)
            await touch(cdp, [(rect["x"] - 35, rect["y"]), (rect["x"] + 35, rect["y"])], steps=12, spread=70)
            mid = await page.evaluate(STATE)
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(300)
            await touch(cdp, [(rect["x"], rect["y"] + 60)], steps=14, dy=-220)
            after = await page.evaluate(STATE)
            rec["after_pinch_one_finger"] = {"scrollY": after["scrollY"], "page_scrolled": after["scrollY"] > 40,
                                             "center_changed": mid["center"] != after["center"], "zoom_changed": mid["zoom"] != after["zoom"]}

            # 핀 위에서 시작한 한 손가락 스와이프 → 스크롤만
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(300)
            pin = await page.evaluate("""() => { const vp = document.getElementById('mapViewport').getBoundingClientRect();
              const e = Array.from(document.querySelectorAll('.shop-pin')).map(x => x.getBoundingClientRect())
                .find(r => r.width > 0 && r.top > vp.top + 30 && r.bottom < vp.bottom - 30);
              return e ? {x: e.left + e.width/2, y: e.top + e.height/2} : null; }""")
            if pin:
                popup_before = (await page.evaluate(STATE))["popup"]
                await touch(cdp, [(pin["x"], pin["y"] + 40)], steps=14, dy=-200)
                st2 = await page.evaluate(STATE)
                rec["swipe_from_pin"] = {"scrollY": st2["scrollY"], "page_scrolled": st2["scrollY"] > 30,
                                         "popup_opened": (not popup_before) and st2["popup"]}

            # ＋ 버튼 실제 탭
            zb = await page.evaluate("() => { const r = document.getElementById('zoomInBtn').getBoundingClientRect(); return {x: r.left+r.width/2, y: r.top+r.height/2}; }")
            z_before = (await page.evaluate(STATE))["zoom"]
            await tap(cdp, zb["x"], zb["y"])
            await page.wait_for_timeout(1200)
            z_after = (await page.evaluate(STATE))["zoom"]
            rec["zoom_btn_tap"] = {"before": z_before, "after": z_after, "changed": z_before != z_after}
            out[mode] = rec

        out["phone_errors"] = [l for l in logs if l[0] in ("error", "pageerror")]
        await ctx.close()

        # 데스크톱: 터치 없음 → 마우스 드래그로 지도 이동
        ctx2 = await b.new_context(viewport={"width": 1280, "height": 900})
        p2 = await ctx2.new_page()
        logs2 = []
        p2.on("console", lambda m: logs2.append((m.type, m.text[:200])))
        p2.on("pageerror", lambda e: logs2.append(("pageerror", str(e)[:200])))
        await p2.goto(URL, wait_until="domcontentloaded")
        await p2.wait_for_timeout(6000)
        desk = {}
        for mode in ["naver", "google", "osm"]:
            await p2.click(f'#mapModeSwitch .mode-btn[data-mode="{mode}"]')
            await p2.wait_for_timeout(2200)
            before = await p2.evaluate(STATE)
            box = await p2.evaluate("() => { const r = document.getElementById('mapViewport').getBoundingClientRect(); return {x: r.left + r.width/2, y: r.top + r.height/2}; }")
            await p2.mouse.move(box["x"], box["y"])
            await p2.mouse.down()
            await p2.mouse.move(box["x"] + 10, box["y"] + 120, steps=12)
            await p2.mouse.up()
            await p2.wait_for_timeout(1200)
            after = await p2.evaluate(STATE)
            desk[mode] = {"center_before": before["center"], "center_after": after["center"],
                          "mouse_drag_moved": before["center"] != after["center"]}
        desk["errors"] = [l for l in logs2 if l[0] in ("error", "pageerror")]
        out["desktop"] = desk
        await b.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))

asyncio.run(main())
