#!/usr/bin/env python3
"""v23 확인용 스크린샷 — 두 손가락 이동 전/후(지도 영역만), 두 손가락 확대 후"""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")
OUT = Path("shots/send")


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def two_finger(cdp, cx, cy, dx, dy, steps=14):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                "touchPoints": [pt(cx - 45, cy, 0), pt(cx + 45, cy, 1)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx - 45 + dx * f, cy + dy * f, 0), pt(cx + 45 + dx * f, cy + dy * f, 1)]})
        await asyncio.sleep(0.022)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


async def pinch(cdp, cx, cy, delta, steps=14):
    a0, b0 = cx - 90, cx + 90
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                "touchPoints": [pt(a0, cy, 0), pt(b0, cy, 1)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(a0 - delta * f, cy, 0), pt(b0 + delta * f, cy, 1)]})
        await asyncio.sleep(0.022)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        await p.goto(URL, wait_until="domcontentloaded")
        await p.wait_for_timeout(7000)
        cdp = await ctx.new_cdp_session(p)
        # 서울 지역으로 먼저 좁혀 핀이 보이는 화면에서 확인
        try:
            await p.evaluate("() => { const c = Array.from(document.querySelectorAll('#areaFilters .chip')).find(x => x.textContent.includes('서울')); if (c) c.click(); }")
            await p.wait_for_timeout(2600)
        except Exception as e:
            print('chip', e)
        vp = p.locator("#mapViewport")
        r = await p.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
                             "return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        before = await p.evaluate("() => document.getElementById('naverMap').dataset.center")
        await vp.scroll_into_view_if_needed()
        await p.wait_for_timeout(600)
        await p.screenshot(path=str(OUT / "09-touch-v23-map-before.png"))
        await two_finger(cdp, r["x"], r["y"] + 20, 90, 130)
        await p.wait_for_timeout(1200)
        after = await p.evaluate("() => document.getElementById('naverMap').dataset.center")
        await p.screenshot(path=str(OUT / "09-touch-v23-map-after-two-finger.png"))
        await pinch(cdp, r["x"], r["y"], 80)
        await p.wait_for_timeout(1600)
        zoom = await p.evaluate("() => document.getElementById('naverMap').dataset.zoom")
        await p.screenshot(path=str(OUT / "09-touch-v23-map-after-pinch.png"))
        print("center", before, "->", after, "zoom", zoom)
        await b.close()

asyncio.run(main())
