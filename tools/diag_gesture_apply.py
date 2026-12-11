#!/usr/bin/env python3
"""핀치 종료 시 gestureApply 인자/결과를 그대로 들여다보기 (네이버)"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

WRAP = """() => {
  window.__g = [];
  const orig = window.gestureApply;
  window.gestureApply = function(engine, box, anchor, x, y, zoom) {
    const before = (() => { try { return {z: naverMap.getZoom(), c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)]}; } catch (e) { return null; } })();
    const ret = orig.apply(this, arguments);
    let after = null;
    try {
      after = {z: naverMap.getZoom(), c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)]};
    } catch (e) {}
    window.__g.push({
      t: Math.round(performance.now()), engine, zoom,
      anchor: anchor ? [anchor.lat(), anchor.lng()] : null,
      box: box ? [box.left, box.top, box.w, box.h, box.cx, box.cy] : null,
      x, y, before, after, ret
    });
    return ret;
  };
  return typeof window.gestureApply;
}"""

DUMP = """() => window.__g.splice(0, window.__g.length)"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        page.on("pageerror", lambda e: print("PAGEERROR", str(e)[:300]))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(80):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(4000)
        print("wrap:", await page.evaluate(WRAP))
        cdp = await ctx.new_cdp_session(page)
        await page.evaluate("() => { naverMap.setZoom(6); naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969)); }")
        await page.wait_for_timeout(600)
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
        await page.wait_for_timeout(900)
        calls = await page.evaluate(DUMP)
        print("calls:", len(calls))
        for c in calls[:2] + calls[-4:]:
            print("  t=", c["t"], "zoom=", round(c["zoom"], 3), "box=", [round(v, 1) for v in (c["box"] or [])],
                  "xy=", [round(c["x"], 1), round(c["y"], 1)], "anchor=", [round(v, 4) for v in (c["anchor"] or [])],
                  "before=", c["before"], "after=", c["after"], "ret=", c["ret"])
        print("final:", await page.evaluate("() => ({z: naverMap.getZoom(), c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)]})"))
        await ctx.close()
        await browser.close()


asyncio.run(main())
