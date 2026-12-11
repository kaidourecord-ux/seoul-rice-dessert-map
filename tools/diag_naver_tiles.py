#!/usr/bin/env python3
"""네이버 지도 핀치 중 타일이 사라지는지 — 타일 요소 수·상태를 계속 확인"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

PROBE = """() => {
  const nv = document.getElementById('naverMap');
  const imgs = Array.from(nv.querySelectorAll('img'));
  const loaded = imgs.filter(i => i.complete && i.naturalWidth > 0).length;
  const visible = imgs.filter(i => {
    const r = i.getBoundingClientRect();
    return r.width > 2 && r.height > 2;
  }).length;
  // 타일을 담는 상위 요소의 상태
  const panes = Array.from(nv.querySelectorAll('div')).slice(0, 6).map(d => ({
    cls: (d.className || '').toString().slice(0, 30),
    op: getComputedStyle(d).opacity, vis: getComputedStyle(d).visibility,
    tr: (d.style.transform || '').slice(0, 40)
  }));
  return {imgs: imgs.length, loaded, visible,
          sample: imgs.slice(0, 2).map(i => (i.src || '').split('/').slice(-3).join('/') + ' ' + Math.round(i.getBoundingClientRect().width)),
          panes,
          layerTr: document.getElementById('mapScaleLayer').style.transform.slice(0, 40)};
}"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        page.on("pageerror", lambda e: print("PAGEERROR", str(e)[:200]))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(80):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(4500)
        print("idle:", await page.evaluate(PROBE))
        cdp = await ctx.new_cdp_session(page)
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        cx, cy = r["x"], r["y"]
        d0 = 45
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - d0, cy, 0), pt(cx + d0, cy, 1)]})
        for s in range(1, 31):
            f = s / 30
            half = d0 + 55 * f
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - half, cy, 0), pt(cx + half, cy, 1)]})
            await asyncio.sleep(0.03)
            p = await page.evaluate(PROBE)
            print(f'{s:>3} imgs={p["imgs"]:>3} loaded={p["loaded"]:>3} vis={p["visible"]:>3} tr={p["layerTr"][:34]}')
            if s in (10, 20, 30):
                await page.screenshot(path=f"/workspace/work/rice-map/shots/touch-v25-diag/naver-tiles-{s:02d}.png")
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(1200)
        print("after:", await page.evaluate(PROBE))
        await ctx.close()
        await browser.close()


asyncio.run(main())
