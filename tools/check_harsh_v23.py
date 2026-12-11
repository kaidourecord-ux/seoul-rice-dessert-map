#!/usr/bin/env python3
"""가혹한 순서 확인 — 한 손가락이 먼저 움직여 페이지 스크롤이 시작된 뒤 두 번째 손가락을 더하는 경우
(실제 폰에서 '두 손가락 이동이 안 되던' 상황 재현)"""
import asyncio, json
from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

STATE = """() => {
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const active = (nv && !nv.classList.contains('map-engine-hidden')) ? nv : lf;
  const c = (active && active.dataset.center) ? active.dataset.center.split(',').map(Number) : null;
  return {scrollY: Math.round(window.scrollY), lat: c ? c[0] : null, lng: c ? c[1] : null,
          zoom: active ? active.dataset.zoom : null};
}"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    res = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        errs = []
        p.on("pageerror", lambda e: errs.append(str(e)[:200]))
        await p.goto(URL, wait_until="domcontentloaded")
        await p.wait_for_timeout(7000)
        cdp = await ctx.new_cdp_session(p)
        for mode in ["naver", "google"]:
            await p.evaluate("m => document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]').click()", mode)
            await p.wait_for_timeout(2600)
            await p.evaluate("window.scrollTo(0, 0)")
            await p.wait_for_timeout(300)
            r = await p.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
                                 "return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
            before = await p.evaluate(STATE)
            # ① 손가락 하나로 위로 60px (페이지 스크롤이 시작됨)
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(r["x"], r["y"] + 60, 0)]})
            for i in range(1, 9):
                await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(r["x"], r["y"] + 60 - 60 * i / 8, 0)]})
                await asyncio.sleep(0.02)
            mid = await p.evaluate(STATE)
            # ② 두 번째 손가락 추가 → 가로로 120px 이동
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
                pt(r["x"] - 60, r["y"], 0), pt(r["x"] + 60, r["y"], 1)]})
            await asyncio.sleep(0.05)
            for i in range(1, 13):
                await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                    pt(r["x"] - 60 + 60 * i / 12, r["y"], 0), pt(r["x"] + 60 + 60 * i / 12, r["y"], 1)]})
                await asyncio.sleep(0.02)
            after = await p.evaluate(STATE)
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            await p.wait_for_timeout(900)
            done = await p.evaluate(STATE)
            res[mode] = {"before": before, "after_scroll_start": mid, "during_two_finger": after, "after_release": done,
                         "map_moved": before["lng"] != after["lng"],
                         "page_frozen_during_gesture": mid["scrollY"] == after["scrollY"]}
        res["pageerrors"] = errs
        await b.close()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    open("shots/touch-v23-live/harsh-sequence.json", "w").write(json.dumps(res, ensure_ascii=False, indent=2))


asyncio.run(main())
