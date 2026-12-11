#!/usr/bin/env python3
"""쌀디저트 지도 v25 — CSS transform 연속 핀치 줌 빠른 확인 (로컬)"""
import asyncio
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "shots/touch-v25-smoke")
MODE = sys.argv[2] if len(sys.argv) > 2 else "naver"
OUT.mkdir(parents=True, exist_ok=True)

handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
handler.log_message = lambda *a, **k: None
server = ThreadingHTTPServer(("127.0.0.1", 8897), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:8897/index.html"

PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

REC = """() => {
  window.__f = [];
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const el = (nv && !nv.classList.contains('map-engine-hidden')) ? nv : lf;
  window.__el = el;
  const loop = () => {
    const t = el.style.transform || getComputedStyle(el).transform;
    window.__f.push({t: Math.round(performance.now()), tr: el.style.transform, z: el.dataset.zoom, c: el.dataset.center});
    window.__raf = requestAnimationFrame(loop);
  };
  loop();
  return true;
}"""

STATE = """() => {
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const naverOn = nv && !nv.classList.contains('map-engine-hidden');
  const active = naverOn ? nv : lf;
  const c = active.dataset.center ? active.dataset.center.split(',').map(Number) : null;
  return {
    lat: c ? c[0] : null, lng: c ? c[1] : null,
    zoom: active.dataset.zoom, engine: naverOn ? 'naver' : 'leaflet',
    scrollY: Math.round(window.scrollY),
    transform: active.style.transform,
    computed: getComputedStyle(active).transform,
  };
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
        page.on("console", lambda m: logs.append((m.type, m.text[:300])))
        page.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:300])))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            gone = await page.evaluate("() => !document.getElementById('splash') && !document.documentElement.classList.contains('splash-lock')")
            if gone:
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(3000)
        cdp = await ctx.new_cdp_session(page)
        if MODE != "naver":
            await page.evaluate("m => { const b = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]'); if (b) b.click(); }", MODE)
            await page.wait_for_timeout(3000)
        print("state before:", await page.evaluate(STATE))
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        cx, cy = r["x"], r["y"]
        await page.evaluate(REC)

        # 핀치 확대 (원 45px 간격 → 벌리기)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - 45, cy, 0), pt(cx + 45, cy, 1)]})
        shots = []
        for s in range(1, 25):
            f = s / 24
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - 45 - 60 * f, cy, 0), pt(cx + 45 + 60 * f, cy, 1)]})
            await asyncio.sleep(0.02)
            if s in (6, 12, 18, 24):
                p = OUT / f"smoke-{MODE}-zoom-in-{s:02d}.png"
                await page.screenshot(path=str(p))
                shots.append(str(p))
                print(s, await page.evaluate("() => window.__el.style.transform"), await page.evaluate(STATE))
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(600)
        after = await page.evaluate(STATE)
        print("after release (600ms):", after)
        await page.screenshot(path=str(OUT / f"smoke-{MODE}-after-zoom-in.png"))
        await page.wait_for_timeout(2000)
        print("after release (2.6s):", await page.evaluate(STATE))

        frames = await page.evaluate("() => { cancelAnimationFrame(window.__raf); return window.__f; }")
        scales = []
        for fr in frames:
            t = fr.get("tr") or ""
            if "scale(" in t:
                try:
                    scales.append(round(float(t.split("scale(")[1].split(")")[0]), 4))
                except Exception:
                    pass
        uniq = sorted(set(scales))
        # 연속성: 이웃한 프레임 배율 차이의 최대값
        diffs = [round(abs(b - a), 4) for a, b in zip(scales, scales[1:])]
        print("transform frames:", len(scales), "distinct:", len(uniq), "min/max:", (uniq[0], uniq[-1]) if uniq else None)
        print("max相邻 frame scale diff:", max(diffs) if diffs else None)
        print("zoom values during gesture:", sorted(set(fr["z"] for fr in frames if fr["z"])))
        errs = [l for l in logs if l[0] in ("error", "pageerror")]
        print("console errors:", errs)
        await ctx.close()
        await browser.close()


asyncio.run(main())
