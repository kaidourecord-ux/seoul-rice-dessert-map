#!/usr/bin/env python3
"""네이버 줌이 언제 6으로 돌아가는지 이벤트 타임라인으로 확인"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

LISTEN = """() => {
  window.__t = [];
  const rec = (kind, extra) => {
    let z = null; try { z = naverMap.getZoom(); } catch (e) {}
    window.__t.push({t: Math.round(performance.now()), kind, z,
                     act: (typeof twoFinger !== 'undefined') ? twoFinger.active : null,
                     eng: (typeof twoFinger !== 'undefined') ? twoFinger.engZoom : null,
                     s: (typeof twoFinger !== 'undefined') ? Math.round(twoFinger.scale * 1000) / 1000 : null,
                     ex: extra || null});
  };
  ['zoom_changed', 'idle', 'bounds_changed'].forEach(k => {
    try { naver.maps.Event.addListener(naverMap, k, () => rec(k)); } catch (e) {}
  });
  const oz = naverMap.setZoom.bind(naverMap);
  naverMap.setZoom = function(...a) { rec('SETZOOM', String(a[0])); return oz(...a); };
  const oc = naverMap.setCenter.bind(naverMap);
  window.__cc = 0;
  naverMap.setCenter = function(...a) { window.__cc++; rec('setCenter', null); return oc(...a); };
  return true;
}"""

DUMP = """() => window.__t.splice(0, window.__t.length)"""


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
        await page.wait_for_timeout(700)
        await page.evaluate(LISTEN)
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        cx, cy = r["x"], r["y"]
        d0 = 45
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - d0, cy, 0), pt(cx + d0, cy, 1)]})
        for s in range(1, 25):
            f = s / 24
            half = d0 + d0 * f
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - half, cy, 0), pt(cx + half, cy, 1)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(1200)
        evs = await page.evaluate(DUMP)
        # setCenter가 너무 많으니 요약
        for e in evs:
            if e["kind"] == "setCenter":
                continue
            print(e)
        print("setCenter 호출 수:", sum(1 for e in evs if e["kind"] == "setCenter"))
        print("final:", await page.evaluate("() => ({z: naverMap.getZoom(), c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)]})"))
        await ctx.close()
        await browser.close()


asyncio.run(main())
