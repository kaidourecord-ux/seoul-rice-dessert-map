#!/usr/bin/env python3
"""네이버 SDK가 두 손가락 터치를 못 보게 막으면(캡처 단계 stopPropagation) 줌이 유지되는지"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

BLOCK = """() => {
  const vp = document.getElementById('mapViewport');
  const guard = e => {
    if (e.touches && e.touches.length >= 2) { e.stopPropagation(); }
    else if (e.type === 'touchend' && e.changedTouches && e.changedTouches.length >= 1 && window.__wasTwo) { e.stopPropagation(); window.__wasTwo = false; }
    if (e.touches && e.touches.length >= 2) window.__wasTwo = true;
  };
  ['touchstart', 'touchmove', 'touchend', 'touchcancel'].forEach(t => vp.addEventListener(t, guard, { capture: true, passive: false }));
  return true;
}"""

LISTEN = """() => {
  window.__t = [];
  const rec = (kind, extra) => {
    let z = null; try { z = naverMap.getZoom(); } catch (e) {}
    window.__t.push({t: Math.round(performance.now()), kind, z, act: twoFinger.active, eng: twoFinger.engZoom});
  };
  ['zoom_changed', 'idle'].forEach(k => { try { naver.maps.Event.addListener(naverMap, k, () => rec(k)); } catch (e) {} });
  const oz = naverMap.setZoom.bind(naverMap);
  naverMap.setZoom = function(...a) { rec('SETZOOM', String(a[0])); return oz(...a); };
  return true;
}"""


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
        print("block:", await page.evaluate(BLOCK))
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
        for e in await page.evaluate("() => window.__t.splice(0, window.__t.length)"):
            print(e)
        print("final:", await page.evaluate("() => ({z: naverMap.getZoom(), c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)]})"))
        # 2번째: 1.16배 핀치
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - 45, cy, 0), pt(cx + 45, cy, 1)]})
        for s in range(1, 25):
            f = s / 24
            half = 45 + 7.2 * f
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - half, cy, 0), pt(cx + half, cy, 1)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(1400)
        print("final2:", await page.evaluate("() => ({z: naverMap.getZoom(), c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)], ms: [mapView.lat.toFixed(4), mapView.lng.toFixed(4), mapView.zoom]})"))
        await ctx.close()
        await browser.close()


asyncio.run(main())
