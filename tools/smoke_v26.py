#!/usr/bin/env python3
"""v26 로컬 스모크 — 버튼 상태·touch-action·콘솔 오류만 빠르게 확인"""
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
srv = ThreadingHTTPServer(("127.0.0.1", 8902), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(
            viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
            user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")
        p = await ctx.new_page()
        logs = []
        p.on("console", lambda m: logs.append((m.type, m.text[:300])))
        p.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:400])))
        await p.goto("http://127.0.0.1:8902/index.html", wait_until="domcontentloaded")
        await p.wait_for_timeout(6000)
        info = await p.evaluate("""() => {
          const btn = document.getElementById('moveBtn');
          return {
            splash: !!document.getElementById('splash'),
            splashLock: document.documentElement.classList.contains('splash-lock'),
            moveLabel: btn ? btn.innerText.replace(/\\s+/g, ' ').trim() : null,
            moveOn: btn ? btn.classList.contains('on') : null,
            vpClass: document.getElementById('mapViewport').className,
            vpTA: getComputedStyle(document.getElementById('mapViewport')).touchAction,
            mapTA: getComputedStyle(document.getElementById('map')).touchAction,
            mode: mapMode,
            mapModeOn: document.querySelector('#mapModeSwitch .mode-btn.on').dataset.mode,
            rows: document.querySelectorAll('#shopList .shop-row').length,
            places: document.getElementById('filteredLabel').textContent,
            moveMode: typeof mapMoveMode === 'undefined' ? 'undef' : mapMoveMode,
            hasTwoFinger: typeof twoFinger === 'undefined' ? 'removed' : 'present',
            title: (() => { const t = document.getElementById('mapTitle');
              return {w: t.clientWidth, sw: t.scrollWidth, text: t.innerText}; })(),
          };
        }""")
        print(json.dumps(info, ensure_ascii=False, indent=2))
        print("errors:", [l for l in logs if l[0] in ("error", "pageerror")][:8])
        await p.screenshot(path=str(ROOT / "shots" / "v26-local" / "smoke-scroll.png"))
        await p.evaluate("() => document.getElementById('moveBtn').click()")
        await p.wait_for_timeout(1200)
        info2 = await p.evaluate("""() => {
          const btn = document.getElementById('moveBtn');
          return {label: btn.innerText.replace(/\\s+/g, ' ').trim(), on: btn.classList.contains('on'),
                  pressed: btn.getAttribute('aria-pressed'),
                  vpClass: document.getElementById('mapViewport').className,
                  vpTA: getComputedStyle(document.getElementById('mapViewport')).touchAction,
                  mapTA: getComputedStyle(document.getElementById('map')).touchAction,
                  moveMode: mapMoveMode};
        }""")
        print(json.dumps(info2, ensure_ascii=False, indent=2))
        await p.screenshot(path=str(ROOT / "shots" / "v26-local" / "smoke-move.png"))
        await b.close()


asyncio.run(main())
