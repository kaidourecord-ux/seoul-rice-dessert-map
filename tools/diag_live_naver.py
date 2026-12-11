#!/usr/bin/env python3
"""라이브 네이버 모드 핀치 진단 — 엔진 줌/변환/버튼을 직접 읽어 확인"""
import asyncio
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

PROBE = """() => {
  const out = {hasNaverMap: typeof naverMap !== 'undefined' && !!naverMap, hasMap: typeof map !== 'undefined' && !!map};
  try { out.naverZoom = naverMap ? naverMap.getZoom() : null; } catch (e) { out.naverZoom = 'err'; }
  try { out.naverCenter = naverMap ? [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)] : null; } catch (e) {}
  try { out.leafletZoom = map ? map.getZoom() : null; } catch (e) {}
  out.mapView = typeof mapView !== 'undefined' ? [mapView.lat.toFixed(4), mapView.lng.toFixed(4), mapView.zoom] : null;
  out.mapMode = typeof mapMode !== 'undefined' ? mapMode : null;
  out.two = typeof twoFinger !== 'undefined' ? {active: twoFinger.active, engZoom: twoFinger.engZoom, visZoom: twoFinger.visZoom, scale: twoFinger.scale} : null;
  const nv = document.getElementById('naverMap');
  out.transform = nv.style.transform;
  out.datasetZoom = nv.dataset.zoom;
  return out;
}"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        logs = []
        page.on("console", lambda m: logs.append((m.type, m.text[:200])))
        page.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:200])))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(80):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(4000)
        cdp = await ctx.new_cdp_session(page)
        print("init:", await page.evaluate(PROBE))
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        cx, cy = r["x"], r["y"]

        async def pinch(delta, steps=24, gap0=45, label=""):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                       "touchPoints": [pt(cx - gap0, cy, 0), pt(cx + gap0, cy, 1)]})
            samples = []
            for s in range(1, steps + 1):
                f = s / steps
                await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                    pt(cx - gap0 - delta * f, cy, 0), pt(cx + gap0 + delta * f, cy, 1)]})
                await asyncio.sleep(0.02)
                if s % 6 == 0:
                    p = await page.evaluate(PROBE)
                    samples.append((s, p["two"], p["naverZoom"], (p["transform"] or "")[:70]))
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            await page.wait_for_timeout(900)
            for smp in samples:
                print("  ", label, smp)
            print(label, "after:", await page.evaluate(PROBE))

        print("--- pinch in ---")
        await pinch(60, label="in")
        print("--- pinch in 2 ---")
        await pinch(60, label="in2")
        print("--- pinch out ---")
        await pinch(-60, gap0=105, label="out")
        print("--- pinch out 2 ---")
        await pinch(-60, gap0=105, label="out2")
        z0 = await page.evaluate(PROBE)
        await page.click("#zoomInBtn")
        await page.wait_for_timeout(1200)
        z1 = await page.evaluate(PROBE)
        await page.click("#zoomOutBtn")
        await page.wait_for_timeout(1200)
        z2 = await page.evaluate(PROBE)
        print("buttons:", z0["naverZoom"], "->", z1["naverZoom"], "->", z2["naverZoom"])
        errs = [l for l in logs if l[0] in ("error", "pageerror")]
        print("errors:", errs[:5])
        await page.screenshot(path="/workspace/work/rice-map/shots/touch-v25-live/live-naver-diag-end.png")
        await ctx.close()
        await browser.close()


asyncio.run(main())
