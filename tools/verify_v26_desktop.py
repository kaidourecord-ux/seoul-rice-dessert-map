#!/usr/bin/env python3
"""v26 데스크톱 확인 — 마우스 기본 드래그 유지, 버튼도 정상 동작, 스플래시·76곳 그대로"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"

ENG = """() => {
  const nv = document.getElementById('naverMap');
  const nvOn = nv && !nv.classList.contains('map-engine-hidden');
  let lat = null, lng = null, zoom = null, opt = null;
  try {
    if (nvOn && naverMap) { const c = naverMap.getCenter(); lat = c.lat(); lng = c.lng(); zoom = naverMap.getZoom();
      const o = naverMap.getOptions(); opt = {draggable: o.draggable, pinchZoom: o.pinchZoom}; }
    else if (map) { const c = map.getCenter(); lat = c.lat; lng = c.lng; zoom = map.getZoom();
      opt = {dragging: map.dragging.enabled(), touchZoom: map.touchZoom.enabled()}; }
  } catch (e) {}
  const btn = document.getElementById('moveBtn');
  const r = (nvOn ? nv : document.getElementById('map')).getBoundingClientRect();
  return {engine: nvOn ? 'naver' : 'leaflet', lat, lng, zoom, opt,
          label: btn.innerText.replace(/\\s+/g, ' ').trim(), on: btn.classList.contains('on'),
          pressed: btn.getAttribute('aria-pressed'),
          cx: r.left + r.width / 2, cy: r.top + r.height / 2,
          scrollY: Math.round(window.scrollY), splash: !!document.getElementById('splash'),
          rows: document.querySelectorAll('#shopList .shop-row').length};
}"""


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1280, "height": 900})
        p = await ctx.new_page()
        logs = []
        p.on("console", lambda m: logs.append((m.type, m.text[:200])))
        p.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:200])))
        await p.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            if await p.evaluate("() => !document.getElementById('splash')"):
                break
            await p.wait_for_timeout(200)
        await p.wait_for_timeout(3500)
        await p.evaluate("() => { const v = document.getElementById('mapViewport'); v.scrollIntoView({block:'center'}); }")
        await p.wait_for_timeout(500)
        s0 = await p.evaluate(ENG)
        print("desktop start:", json.dumps({k: s0[k] for k in ("engine", "lat", "lng", "zoom", "opt", "label", "on", "pressed", "rows")}, ensure_ascii=False))

        # 마우스 드래그로 지도 이동 (기본이 이동 모드)
        await p.mouse.move(s0["cx"], s0["cy"])
        await p.mouse.down()
        for i in range(1, 13):
            await p.mouse.move(s0["cx"], s0["cy"] - 10 * i)
            await asyncio.sleep(0.02)
        await p.mouse.up()
        await p.wait_for_timeout(1200)
        s1 = await p.evaluate(ENG)
        print("after mouse drag:", json.dumps({k: s1[k] for k in ("lat", "lng", "zoom", "scrollY")}, ensure_ascii=False),
              "moved:", abs((s1["lat"] or 0) - (s0["lat"] or 0)) > 0.002)

        # 버튼 한 번 → 스크롤 모드(드래그 꺼짐), 두 번 → 다시 이동 모드
        await p.evaluate("() => document.getElementById('moveBtn').click()")
        await p.wait_for_timeout(700)
        s2 = await p.evaluate(ENG)
        print("after toggle off:", json.dumps({k: s2[k] for k in ("opt", "label", "on", "pressed")}, ensure_ascii=False))
        await p.evaluate("() => document.getElementById('moveBtn').click()")
        await p.wait_for_timeout(700)
        s3 = await p.evaluate(ENG)
        print("after toggle on:", json.dumps({k: s3[k] for k in ("opt", "label", "on", "pressed")}, ensure_ascii=False))

        # 마우스 드래그가 다시 되는가
        await p.mouse.move(s3["cx"], s3["cy"])
        await p.mouse.down()
        for i in range(1, 13):
            await p.mouse.move(s3["cx"], s3["cy"] + 10 * i)
            await asyncio.sleep(0.02)
        await p.mouse.up()
        await p.wait_for_timeout(1200)
        s4 = await p.evaluate(ENG)
        print("drag back:", json.dumps({k: s4[k] for k in ("lat", "lng")}, ensure_ascii=False),
              "moved:", abs((s4["lat"] or 0) - (s3["lat"] or 0)) > 0.002)
        print("splash:", s4["splash"], "rows:", s4["rows"], "errors:", [l for l in logs if l[0] in ("error", "pageerror")][:4])
        await p.screenshot(path="shots/v26-live/desktop-v26.png")
        await b.close()


asyncio.run(main())
