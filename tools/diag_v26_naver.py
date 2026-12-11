#!/usr/bin/env python3
"""v26 네이버 모드 ‘지도 이동’ 진단 — 순정 draggable·pinchZoom이 왜 동작하지 않는지 확인"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        logs = []
        p.on("console", lambda m: logs.append((m.type, m.text[:200])))
        await p.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            if await p.evaluate("() => !document.getElementById('splash')"):
                break
            await p.wait_for_timeout(200)
        await p.wait_for_timeout(3500)
        await p.evaluate("() => { const v = document.getElementById('mapViewport'); v.scrollIntoView({block:'center'}); }")
        await p.wait_for_timeout(600)

        info = await p.evaluate("""() => {
          const nv = document.getElementById('naverMap');
          return {
            naverOn: nv && !nv.classList.contains('map-engine-hidden'),
            mode: mapMode,
            hasMap: !!window.naverMap || typeof naverMap !== 'undefined',
            draggable: (typeof naverMap !== 'undefined' && naverMap) ? naverMap.get('draggable') : null,
            pinchZoom: (typeof naverMap !== 'undefined' && naverMap) ? naverMap.get('pinchZoom') : null,
          };
        }""")
        print("before:", json.dumps(info, ensure_ascii=False))

        await p.evaluate("() => document.getElementById('moveBtn').click()")
        await p.wait_for_timeout(600)

        probe = await p.evaluate("""() => {
          const nv = document.getElementById('naverMap');
          const r = nv.getBoundingClientRect();
          const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
          const el = document.elementFromPoint(cx, cy);
          const chain = [];
          let n = el;
          for (let i = 0; i < 6 && n; i++) { chain.push(n.tagName + (n.id ? '#' + n.id : '') + (n.className && typeof n.className === 'string' ? '.' + n.className.split(' ').join('.') : '') + ' ta=' + getComputedStyle(n).touchAction); n = n.parentElement; }
          window.__ev = [];
          try {
            ['touchstart','touchmove','touchend','dragstart','drag','dragend','pinchstart','pinch','pinchend','zoomstart','zoomend'].forEach(t => {
              naver.maps.Event.addListener(naverMap, t, () => window.__ev.push(t));
            });
          } catch (e) { window.__evErr = String(e); }
          return {cx: cx, cy: cy, el: el ? el.tagName : null, chain: chain,
                  draggable: naverMap.get('draggable'), pinchZoom: naverMap.get('pinchZoom'),
                  vpTA: getComputedStyle(document.getElementById('mapViewport')).touchAction,
                  nvTA: getComputedStyle(nv).touchAction,
                  zoom: naverMap.getZoom(), center: [naverMap.getCenter().lat(), naverMap.getCenter().lng()],
                  cls: document.getElementById('mapViewport').className};
        }""")
        print("move mode:", json.dumps(probe, ensure_ascii=False, indent=2))

        cdp = await ctx.new_cdp_session(p)
        cx, cy = probe["cx"], probe["cy"]
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(cx, cy, 0)]})
        for s in range(1, 15):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(cx, cy - 10 * s, 0)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await p.wait_for_timeout(1200)
        after = await p.evaluate("""() => ({
          ev: window.__ev, evErr: window.__evErr || null,
          zoom: naverMap.getZoom(), center: [naverMap.getCenter().lat(), naverMap.getCenter().lng()],
          scrollY: Math.round(window.scrollY)})""")
        print("after drag:", json.dumps(after, ensure_ascii=False))

        # 클릭(탭) 방식으로 버튼 눌러 보기 (혹시 click 핸들러 문제인지)
        print("errors:", [l for l in logs if l[0] in ("error", "pageerror")][:5])
        await p.screenshot(path="shots/v26-live/diag-naver-move.png")
        await b.close()


asyncio.run(main())
