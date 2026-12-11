#!/usr/bin/env python3
"""v26 네이버 모드 핀치·스크롤 진단 — ‘지도 이동’ 켠 상태에서 핀치 확대와 페이지 스크롤 여부"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

ENG = """() => {
  const nv = document.getElementById('naverMap');
  const nvOn = nv && !nv.classList.contains('map-engine-hidden');
  const r = (nvOn ? nv : document.getElementById('map')).getBoundingClientRect();
  let lat = null, lng = null, zoom = null;
  try {
    if (nvOn && naverMap) { const c = naverMap.getCenter(); lat = c.lat(); lng = c.lng(); zoom = naverMap.getZoom(); }
    else if (map) { const c = map.getCenter(); lat = c.lat; lng = c.lng; zoom = map.getZoom(); }
  } catch (e) {}
  return {engine: nvOn ? 'naver' : 'leaflet', lat, lng, zoom,
          scrollY: Math.round(window.scrollY),
          cx: r.left + r.width / 2, cy: r.top + r.height / 2,
          rect: {top: r.top, left: r.left, w: r.width, h: r.height},
          moveOn: document.getElementById('moveBtn').classList.contains('on')};
}"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        await p.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            if await p.evaluate("() => !document.getElementById('splash')"):
                break
            await p.wait_for_timeout(200)
        await p.wait_for_timeout(3500)
        await p.evaluate("() => { const v = document.getElementById('mapViewport'); v.scrollIntoView({block:'center'}); }")
        await p.wait_for_timeout(600)
        cdp = await ctx.new_cdp_session(p)

        print("start:", json.dumps(await p.evaluate(ENG), ensure_ascii=False))
        await p.evaluate("() => document.getElementById('moveBtn').click()")
        await p.wait_for_timeout(600)
        print("move on:", json.dumps(await p.evaluate(ENG), ensure_ascii=False))

        s = await p.evaluate(ENG)
        cx, cy = s["cx"], s["cy"]
        # 핀치 아웃
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(cx - 42, cy, 0), pt(cx + 42, cy, 1)]})
        for i in range(1, 23):
            f = i / 22
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - 42 - 62 * f, cy, 0), pt(cx + 42 + 62 * f, cy, 1)]})
            await asyncio.sleep(0.022)
        mid = await p.evaluate(ENG)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await p.wait_for_timeout(1400)
        end = await p.evaluate(ENG)
        print("pinch mid:", json.dumps(mid, ensure_ascii=False))
        print("pinch end:", json.dumps(end, ensure_ascii=False))

        # 한 손가락 위로 밀기 → 지도 이동, 페이지 고정?
        s = await p.evaluate(ENG)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(s["cx"], s["cy"], 0)]})
        for i in range(1, 15):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(s["cx"], s["cy"] - 10 * i, 0)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await p.wait_for_timeout(1200)
        print("after pan:", json.dumps(await p.evaluate(ENG), ensure_ascii=False))

        # 스크롤 모드로 돌아가 한 손가락 밀기 → 페이지 스크롤
        await p.evaluate("() => document.getElementById('moveBtn').click()")
        await p.wait_for_timeout(500)
        s = await p.evaluate(ENG)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(s["cx"], s["cy"], 0)]})
        for i in range(1, 15):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(s["cx"], s["cy"] - 14 * i, 0)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await p.wait_for_timeout(1200)
        print("scroll mode swipe:", json.dumps(await p.evaluate(ENG), ensure_ascii=False))
        await b.close()


asyncio.run(main())
