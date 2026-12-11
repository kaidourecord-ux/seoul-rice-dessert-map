#!/usr/bin/env python3
"""라이브 네이버 — setCenter/setZoom 호출 추적 (누가 언제 지도를 옮기는지)"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

WRAP = """() => {
  window.__log = [];
  const wrap = (name) => {
    const orig = naverMap[name].bind(naverMap);
    naverMap[name] = function(...args) {
      let desc = args.map(a => {
        try {
          if (a && typeof a.lat === 'function') return a.lat().toFixed(4) + ',' + a.lng().toFixed(4);
          return typeof a === 'object' ? JSON.stringify(a) : String(a);
        } catch (e) { return '?'; }
      }).join(' | ');
      const st = (new Error().stack || '').split('\\n').slice(1, 4).map(s => s.trim().slice(0, 60)).join(' <- ');
      window.__log.push({t: Math.round(performance.now()), name, desc, st});
      return orig(...args);
    };
  };
  ['setCenter', 'setZoom', 'morph', 'refresh', 'panTo', 'fitBounds', 'panToBounds'].forEach(n => { try { wrap(n); } catch (e) {} });
  return true;
}"""

DUMP = """() => {
  const out = window.__log.splice(0, window.__log.length);
  let z = null, c = null;
  try { z = naverMap.getZoom(); c = naverMap.getCenter().lat().toFixed(4) + ',' + naverMap.getCenter().lng().toFixed(4); } catch (e) {}
  return {calls: out, nowZoom: z, nowCenter: c};
}"""

PROBE = """() => {
  const nv = document.getElementById('naverMap');
  let z = null; try { z = naverMap.getZoom(); } catch (e) {}
  return {zoom: z, tr: nv.style.transform, ms: typeof mapView !== 'undefined' ? [mapView.lat.toFixed(4), mapView.lng.toFixed(4), mapView.zoom] : null,
          two: {eng: twoFinger.engZoom, vis: twoFinger.visZoom, s: twoFinger.scale, active: twoFinger.active}};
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
        cdp = await ctx.new_cdp_session(page)
        await page.evaluate(WRAP)
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2, l: b.left, tp: b.top, w: b.width, h: b.height}; }")
        print("viewport rect:", r)
        print("before:", await page.evaluate(PROBE))
        cx, cy = r["x"], r["y"]
        gap0 = 45
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - gap0, cy, 0), pt(cx + gap0, cy, 1)]})
        for s in range(1, 25):
            f = s / 24
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - gap0 - 60 * f, cy, 0), pt(cx + gap0 + 60 * f, cy, 1)]})
            await asyncio.sleep(0.02)
        print("mid:", await page.evaluate(PROBE))
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(60)
        print("right after end:", await page.evaluate(PROBE))
        dump = await page.evaluate(DUMP)
        for c in dump["calls"]:
            print("  ", c["t"], c["name"], c["desc"][:60], "|", c["st"][:110])
        print("now:", dump["nowZoom"], dump["nowCenter"])
        await page.wait_for_timeout(1500)
        print("1.5s later:", await page.evaluate(PROBE))
        dump2 = await page.evaluate(DUMP)
        for c in dump2["calls"]:
            print("  LATE", c["t"], c["name"], c["desc"][:60], "|", c["st"][:110])
        print("now2:", dump2["nowZoom"], dump2["nowCenter"])
        await ctx.close()
        await browser.close()


asyncio.run(main())
