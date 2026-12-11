#!/usr/bin/env python3
"""핀치 중 타일 공백(회색/베이지)이 생기는지 — 제스처 중 타일 수를 계속 세어 봄"""
import asyncio
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
MODE = sys.argv[1] if len(sys.argv) > 1 else "osm"
OUT = ROOT / "shots" / "touch-v25-diag"
OUT.mkdir(parents=True, exist_ok=True)
handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
handler.log_message = lambda *a, **k: None
server = ThreadingHTTPServer(("127.0.0.1", 8895), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:8895/index.html"

PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

PROBE = """() => {
  const el = document.getElementById('map');
  const nv = document.getElementById('naverMap');
  const tiles = el.querySelectorAll('img.leaflet-tile');
  let loaded = 0, total = 0;
  tiles.forEach(t => { total++; if (t.classList.contains('leaflet-tile-loaded')) loaded++; });
  const tileZ = new Set();
  tiles.forEach(t => { const m = (t.src||'').match(/\\/(\\d+)\\//); if (m) tileZ.add(m[1]); });
  return {tiles: total, loaded: loaded, srcZooms: Array.from(tileZ).join(','),
          z: el.dataset.zoom, tr: el.style.transform || ''};
}"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(3500)
        cdp = await ctx.new_cdp_session(page)
        if MODE != "naver":
            await page.evaluate("m => { const b = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]'); if (b) b.click(); }", MODE)
            await page.wait_for_timeout(3000)
        print("start:", await page.evaluate(PROBE))
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left+w/2, y: b.top+b.height/2}; }".replace("w/2", "b.width/2"))
        cx, cy = r["x"], r["y"]
        gap0 = 45
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - gap0, cy, 0), pt(cx + gap0, cy, 1)]})
        for s in range(1, 61):
            f = s / 60
            d = 55 * f
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - gap0 - d, cy, 0), pt(cx + gap0 + d, cy, 1)]})
            await asyncio.sleep(0.04)
            p = await page.evaluate(PROBE)
            print(f'{s:>3} z={p["z"]:>4} tiles={p["tiles"]:>2} loaded={p["loaded"]:>2} srcZ={p["srcZooms"]:>6} {p["tr"][:60]}')
            if p["loaded"] == 0 or s in (20, 40, 60):
                await page.screenshot(path=str(OUT / f"diag-{MODE}-n{s:02d}.png"))
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(1200)
        print("end:", await page.evaluate(PROBE))
        await page.screenshot(path=str(OUT / f"diag-{MODE}-end.png"))
        await ctx.close()
        await browser.close()


asyncio.run(main())
