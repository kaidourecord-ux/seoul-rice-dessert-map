#!/usr/bin/env python3
"""앱의 #mapScaleLayer에 직접 배율을 걸었다 뺐을 때 네이버 줌이 되돌아가는지"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

PROBE = """() => {
  const l = document.getElementById('mapScaleLayer');
  return {z: naverMap.getZoom(),
          c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)],
          tr: (l.style.transform || '').slice(0, 40)};
}"""

SET = """(v) => {
  const l = document.getElementById('mapScaleLayer');
  l.style.transformOrigin = '0 0';
  if (v === 0) { l.style.transform = ''; }
  else { l.style.transform = 'translate3d(180px,236px,0) scale(' + v + ') translate3d(-180px,-236px,0)'; }
  return l.style.transform;
}"""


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
        await page.wait_for_timeout(4000)
        await page.evaluate("() => { naverMap.setZoom(6); naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969)); }")
        await page.wait_for_timeout(700)
        print("base:", await page.evaluate(PROBE))
        print("scale 1.16 걸기:", await page.evaluate(SET, 1.16))
        await page.wait_for_timeout(150)
        print("  scaled:", await page.evaluate(PROBE))
        await page.evaluate("() => { naverMap.setZoom(7); }")
        await page.wait_for_timeout(120)
        print("  zoom 7:", await page.evaluate(PROBE))
        for i in range(8):
            await page.evaluate("() => naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969))")
            await asyncio.sleep(0.03)
        print("  after centers:", await page.evaluate(PROBE))
        print("배율 제거:", await page.evaluate(SET, 0))
        await page.evaluate("() => naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969))")
        await page.wait_for_timeout(120)
        print("  unscaled:", await page.evaluate(PROBE))
        await page.wait_for_timeout(600)
        print("  +0.7s:", await page.evaluate(PROBE))
        await ctx.close()
        await browser.close()


asyncio.run(main())
