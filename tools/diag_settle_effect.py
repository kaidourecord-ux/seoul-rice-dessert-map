#!/usr/bin/env python3
"""정착 애니메이션이 네이버 재정렬을 부르는지 확인 (A: 배율 정확히 2배=정착 없음, B: 정착 제거)"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

NOSE = """() => {
  const of = window.finishTwoFinger;
  window.finishTwoFinger = function() {
    of.apply(this, arguments);
    const l = document.getElementById('mapScaleLayer');
    l.style.transition = 'none'; l.style.transform = ''; l.style.willChange = '';
  };
  return true;
}"""

PROBE = """() => ({z: naverMap.getZoom(),
  c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)],
  ms: [mapView.lat.toFixed(4), mapView.lng.toFixed(4), mapView.zoom]})"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def pinch(cdp, page, cx, cy, d0, d1, steps=24):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                               "touchPoints": [pt(cx - d0, cy, 0), pt(cx + d0, cy, 1)]})
    for s in range(1, steps + 1):
        f = s / steps
        half = d0 + (d1 - d0) * f
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx - half, cy, 0), pt(cx + half, cy, 1)]})
        await asyncio.sleep(0.02)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page.wait_for_timeout(1200)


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
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        cx, cy = r["x"], r["y"]

        await page.evaluate("() => { naverMap.setZoom(6); naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969)); }")
        await page.wait_for_timeout(700)
        print("A base:", await page.evaluate(PROBE))
        print("A: 정확히 2배 핀치 (visZoom 6 -> 7, 정착 없음)")
        await pinch(cdp, page, cx, cy, 45, 90)
        print("A after:", await page.evaluate(PROBE))
        await page.wait_for_timeout(800)
        print("A +2s:", await page.evaluate(PROBE))

        await page.evaluate("() => { naverMap.setZoom(6); naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969)); }")
        await page.wait_for_timeout(700)
        await page.evaluate(NOSE)
        print("B base:", await page.evaluate(PROBE))
        print("B: 1.16배 핀치 + 정착 애니메이션 제거")
        await pinch(cdp, page, cx, cy, 45, 52.2)
        print("B after:", await page.evaluate(PROBE))
        await page.wait_for_timeout(800)
        print("B +2s:", await page.evaluate(PROBE))
        await ctx.close()
        await browser.close()


asyncio.run(main())
