#!/usr/bin/env python3
"""핀치 종료 직후 네이버 맵 이벤트·줌을 세밀 추적"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

LISTEN = """() => {
  window.__ev = [];
  const snap = (kind) => {
    let z = null, c = null;
    try { z = naverMap.getZoom(); const cc = naverMap.getCenter(); c = cc.lat().toFixed(4) + ',' + cc.lng().toFixed(4); } catch (e) {}
    window.__ev.push({t: Math.round(performance.now()), kind, z, c});
  };
  ['idle', 'zoom_changed', 'center_changed', 'bounds_changed', 'size_changed'].forEach(k => {
    try { naver.maps.Event.addListener(naverMap, k, () => snap(k)); } catch (e) {}
  });
  window.__poll = setInterval(() => snap('poll'), 50);
  return true;
}"""

DUMP = """() => { clearInterval(window.__poll); return window.__ev.splice(0, window.__ev.length); }"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        page.on("pageerror", lambda e: print("PAGEERROR", str(e)[:200]))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(80):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(4000)
        cdp = await ctx.new_cdp_session(page)
        await page.evaluate("() => { naverMap.setZoom(6); naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969)); }")
        await page.wait_for_timeout(600)
        await page.evaluate(LISTEN)
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        cx, cy = r["x"], r["y"]
        gap0 = 45
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - gap0, cy, 0), pt(cx + gap0, cy, 1)]})
        for s in range(1, 25):
            f = s / 24
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - gap0 - 60 * f, cy, 0), pt(cx + gap0 + 60 * f, cy, 1)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(1600)
        for ev in await page.evaluate(DUMP):
            print(ev)
        await ctx.close()
        await browser.close()


asyncio.run(main())
