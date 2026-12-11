#!/usr/bin/env python3
"""진단 — 구글(Leaflet) 모드에서 페이지 스크롤이 먼저 시작된 뒤 두 손가락 이동이 적용되지 않는 원인 추적"""
import asyncio, json
from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        p.on("pageerror", lambda e: print("PAGEERROR", e))
        await p.goto(URL, wait_until="domcontentloaded")
        await p.wait_for_timeout(7000)
        await p.evaluate("m => document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]').click()", "google")
        await p.wait_for_timeout(2600)
        await p.evaluate("""() => {
          window.__dbg = [];
          window.__setView = [];
          if (window.L && L.Map && L.Map.prototype.setView) {
            const orig = L.Map.prototype.setView;
            L.Map.prototype.setView = function (c, z, o) {
              window.__setView.push({c: c && [c.lat, c.lng], z: z, o: o ? JSON.stringify(o) : null});
              return orig.apply(this, arguments);
            };
          }
          const vp = document.getElementById('mapViewport');
          ['touchstart','touchmove','touchend'].forEach(t => vp.addEventListener(t, e => {
            if (window.__dbg.length > 200) return;
            window.__dbg.push({t: e.type, n: e.touches.length, cancelable: e.cancelable,
                               prevented: e.defaultPrevented, y: Math.round(window.scrollY)});
          }, {capture: true, passive: true}));
        }""")
        cdp = await ctx.new_cdp_session(p)
        r = await p.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
                             "return {x: b.left + b.width/2, y: b.top + b.height/2, top: b.top, h: b.height, left: b.left}; }")
        print("rect", r, "scrollY", await p.evaluate("()=>Math.round(window.scrollY)"))
        before = await p.evaluate("() => document.getElementById('map').dataset.center")
        # ① 한 손가락 위로 60px
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(r["x"], r["y"] + 60, 0)]})
        for i in range(1, 9):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(r["x"], r["y"] + 60 - 60 * i / 8, 0)]})
            await asyncio.sleep(0.02)
        print("after onfinger", await p.evaluate("()=>({y:Math.round(window.scrollY), c:document.getElementById('map').dataset.center})"))
        # ② 두 번째 손가락 + 가로 60px
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
            pt(r["x"] - 60, r["y"], 0), pt(r["x"] + 60, r["y"], 1)]})
        await asyncio.sleep(0.05)
        for i in range(1, 13):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(r["x"] - 60 + 60 * i / 12, r["y"], 0), pt(r["x"] + 60 + 60 * i / 12, r["y"], 1)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await p.wait_for_timeout(800)
        after = await p.evaluate("() => document.getElementById('map').dataset.center")
        dbg = await p.evaluate("() => window.__dbg")
        sv = await p.evaluate("() => window.__setView")
        print("before", before, "after", after)
        print("touch log (first 6):", json.dumps(dbg[:6], ensure_ascii=False))
        print("touch log counts:", {k: sum(1 for d in dbg if d['t'] == k) for k in ('touchstart', 'touchmove', 'touchend')})
        print("two-finger moves prevented:", sum(1 for d in dbg if d['t'] == 'touchmove' and d['n'] >= 2 and d['prevented']),
              "/", sum(1 for d in dbg if d['t'] == 'touchmove' and d['n'] >= 2))
        print("cancelable two-finger moves:", sum(1 for d in dbg if d['t'] == 'touchmove' and d['n'] >= 2 and d['cancelable']),
              "/", sum(1 for d in dbg if d['t'] == 'touchmove' and d['n'] >= 2))
        print("setView calls:", len(sv), json.dumps(sv[:4], ensure_ascii=False), "...", json.dumps(sv[-2:], ensure_ascii=False))
        await b.close()

asyncio.run(main())
