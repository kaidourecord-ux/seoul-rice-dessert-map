#!/usr/bin/env python3
"""데스크톱(마우스) 회귀 확인 — 마우스 드래그로 지도 이동, ＋/－/전체, 모드 전환이 그대로인지"""
import asyncio, json
from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"

STATE = """() => {
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const active = (nv && !nv.classList.contains('map-engine-hidden')) ? nv : lf;
  const c = (active && active.dataset.center) ? active.dataset.center.split(',').map(Number) : null;
  return {lat: c ? c[0] : null, lng: c ? c[1] : null, zoom: active ? active.dataset.zoom : null,
          engine: (nv && !nv.classList.contains('map-engine-hidden')) ? 'naver' : 'leaflet'};
}"""


async def main():
    out = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1280, "height": 900})
        p = await ctx.new_page()
        logs = []
        p.on("pageerror", lambda e: logs.append(str(e)[:200]))
        await p.goto(URL, wait_until="domcontentloaded")
        await p.wait_for_timeout(6000)
        r = await p.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
                             "return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        for mode in ["naver", "google"]:
            await p.evaluate("m => document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]').click()", mode)
            await p.wait_for_timeout(2600)
            before = await p.evaluate(STATE)
            await p.mouse.move(r["x"], r["y"])
            await p.mouse.down()
            for i in range(1, 13):
                await p.mouse.move(r["x"] - 10 * i, r["y"] - 6 * i)
                await p.wait_for_timeout(16)
            await p.mouse.up()
            await p.wait_for_timeout(1200)
            after = await p.evaluate(STATE)
            zb = after["zoom"]
            await p.click("#zoomInBtn"); await p.wait_for_timeout(1200)
            zp = (await p.evaluate(STATE))["zoom"]
            await p.click("#zoomOutBtn"); await p.wait_for_timeout(1200)
            zm = (await p.evaluate(STATE))["zoom"]
            await p.click("#fitBtn"); await p.wait_for_timeout(2200)
            zf = (await p.evaluate(STATE))["zoom"]
            out[mode] = {"engine": before["engine"], "mouse_drag_moved": before["lat"] != after["lat"] or before["lng"] != after["lng"],
                         "before": [before["lat"], before["lng"]], "after": [after["lat"], after["lng"]],
                         "zoom_plus": [zb, zp], "zoom_minus": [zp, zm], "fit_zoom": zf}
        out["pageerrors"] = logs
        await b.close()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    open("shots/touch-v23-live/desktop-check.json", "w").write(json.dumps(out, ensure_ascii=False, indent=2))


asyncio.run(main())
