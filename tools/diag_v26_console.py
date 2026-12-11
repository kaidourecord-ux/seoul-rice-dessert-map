#!/usr/bin/env python3
"""스크롤 모드에서 네이버 지도 위를 스와이프할 때 나오는 콘솔 메시지 확인 (v26 이전부터 있던 것인지)"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        logs = []
        p.on("console", lambda m: logs.append((m.type, m.text[:200])))
        p.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:200])))
        await p.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            if await p.evaluate("() => !document.getElementById('splash')"):
                break
            await p.wait_for_timeout(200)
        await p.wait_for_timeout(3500)
        await p.evaluate("() => { const v = document.getElementById('mapViewport'); v.scrollIntoView({block:'center'}); }")
        await p.wait_for_timeout(500)
        cdp = await ctx.new_cdp_session(p)
        r = await p.evaluate("""() => { const b = document.getElementById('mapViewport').getBoundingClientRect();
          return {x: b.left + b.width / 2, y: b.top + b.height / 2}; }""")
        n0 = len(logs)
        for k in range(3):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(r["x"], r["y"] + 60, 0)]})
            for i in range(1, 15):
                await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(r["x"], r["y"] + 60 - 12 * i, 0)]})
                await asyncio.sleep(0.02)
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            await p.wait_for_timeout(700)
        print("scroll-mode swipes:", 3, "| scrollY:", await p.evaluate("() => Math.round(window.scrollY)"))
        print("errors during swipes:", json.dumps(logs[n0:], ensure_ascii=False))
        await b.close()


asyncio.run(main())
