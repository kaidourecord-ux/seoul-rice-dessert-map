#!/usr/bin/env python3
"""핀(가게) 터치 → 말풍선·상세 카드가 열리는지 모드별로 확인"""
import asyncio, json, sys
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

SNAP = """() => ({
  detail: (document.getElementById('detailBox').textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 70),
  niCard: !!document.querySelector('.ni-card'),
  leafletPopup: !!document.querySelector('.leaflet-popup'),
  infoText: (document.querySelector('.ni-card, .leaflet-popup-content') || {}).textContent ? (document.querySelector('.ni-card, .leaflet-popup-content').textContent || '').replace(/\\s+/g,' ').trim().slice(0,60) : '',
  scrollY: Math.round(window.scrollY),
  detailTop: Math.round(document.getElementById('detailBox').getBoundingClientRect().top),
})"""

FIND_PIN = """() => {
  const vp = document.getElementById('mapViewport').getBoundingClientRect();
  const cand = Array.from(document.querySelectorAll('.shop-pin')).filter(e => {
    const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.top > vp.top + 10 && r.bottom < vp.bottom - 10 &&
           r.left > vp.left + 70 && r.right < vp.right - 70;
  });
  if (!cand.length) return null;
  const r = cand[Math.floor(cand.length / 2)].getBoundingClientRect();
  return {x: r.left + r.width / 2, y: r.top + r.height / 2, n: cand.length};
}"""


async def main():
    out = {"url": URL, "modes": {}}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        logs = []
        page.on("console", lambda m: logs.append((m.type, m.text[:200])))
        page.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:200])))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(60):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(2500)
        cdp = await ctx.new_cdp_session(page)

        for mode in ["naver", "google", "osm"]:
            await page.evaluate("m => document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"'+m+'\"]').click()", mode)
            await page.wait_for_timeout(2500)
            # 확대해서 단일 핀이 보이게
            await page.evaluate("() => { document.getElementById('zoomInBtn').click(); }")
            await page.wait_for_timeout(1600)
            await page.evaluate("window.scrollTo(0, 300)")
            await page.wait_for_timeout(400)
            before = await page.evaluate(SNAP)
            pin = await page.evaluate(FIND_PIN)
            rec = {"before": before, "pin": pin}
            if pin:
                await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
                    {"x": pin["x"], "y": pin["y"], "id": 0, "radiusX": 5, "radiusY": 5, "force": 1}]})
                await asyncio.sleep(0.08)
                await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                await page.wait_for_timeout(1600)
                rec["after"] = await page.evaluate(SNAP)
                await page.screenshot(path=f"shots/touch-live/pin-{mode}.png")
                # 두 번째 핀도 눌러 상세 카드로 내려가는지
                pin2 = await page.evaluate(FIND_PIN)
                if pin2:
                    await page.evaluate("window.scrollTo(0, 300)")
                    await page.wait_for_timeout(300)
                    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
                        {"x": pin2["x"], "y": pin2["y"], "id": 0, "radiusX": 5, "radiusY": 5, "force": 1}]})
                    await asyncio.sleep(0.08)
                    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                    await page.wait_for_timeout(1800)
                    rec["after2"] = await page.evaluate(SNAP)
            out["modes"][mode] = rec

        out["errors"] = [l for l in logs if l[0] in ("error", "pageerror")]
        await b.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))

asyncio.run(main())
