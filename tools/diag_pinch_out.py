#!/usr/bin/env python3
"""핀치아웃 프레임 기록 진단 — 큰 배율 변화가 어디서 생기는지 확인"""
import asyncio
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
handler.log_message = lambda *a, **k: None
ThreadingHTTPServer(("127.0.0.1", 8896), handler)
server = ThreadingHTTPServer(("127.0.0.1", 8896), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:8896/index.html"

PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

REC = """() => {
  window.__f = [];
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const el = (nv && !nv.classList.contains('map-engine-hidden')) ? nv : lf;
  if (window.__raf) cancelAnimationFrame(window.__raf);
  const loop = () => {
    window.__f.push({t: Math.round(performance.now()), tr: el.style.transform || '', z: el.dataset.zoom});
    window.__raf = requestAnimationFrame(loop);
  };
  loop();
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
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(3000)
        cdp = await ctx.new_cdp_session(page)
        await page.evaluate("m => { const b = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]'); if (b) b.click(); }", "osm")
        await page.wait_for_timeout(3000)
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        cx, cy = r["x"], r["y"]
        await page.evaluate(REC)
        gap0 = 74
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - gap0, cy, 0), pt(cx + gap0, cy, 1)]})
        for s in range(1, 27):
            f = s / 26
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - gap0 + 62 * f, cy, 0), pt(cx + gap0 - 62 * f, cy, 1)]})
            await asyncio.sleep(0.018)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await asyncio.sleep(0.1)
        frames = await page.evaluate("() => { cancelAnimationFrame(window.__raf); return window.__f; }")
        prev = None
        for fr in frames:
            tr = fr["tr"]
            s = 1.0
            if "scale(" in tr:
                s = float(tr.split("scale(")[1].split(")")[0])
            d = None if prev is None else round(s - prev, 4)
            flag = ""
            if d is not None and abs(d) > 0.06:
                flag = "  <<<<"
            print(f'{fr["t"]:>6} z={fr["z"]:>6} s={s:.4f} d={d}{flag}')
            prev = s
        await ctx.close()
        await browser.close()


asyncio.run(main())
