#!/usr/bin/env python3
"""네이버 지도 컨테이너에 CSS transform을 걸면 SDK가 스스로 중심·줌을 바꾸는지 확인"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

PROBE = """() => {
  const el = document.getElementById('naverMap');
  return {z: naverMap.getZoom(),
          c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)],
          tr: el.style.transform || '', rect: [Math.round(el.getBoundingClientRect().width), Math.round(el.getBoundingClientRect().height)],
          client: [el.clientWidth, el.clientHeight]};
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
        await page.evaluate("() => { naverMap.setZoom(7); naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969)); }")
        await page.wait_for_timeout(800)
        print("baseline:", await page.evaluate(PROBE))

        print("-- transform 걸기 (scale 1.17, 중심 기준) --")
        await page.evaluate("""() => {
          const el = document.getElementById('naverMap');
          el.style.transformOrigin = '0 0';
          el.style.transform = 'translate3d(180px,236px,0) scale(1.17) translate3d(-180px,-236px,0)';
        }""")
        for ms in (60, 300, 800):
            await page.wait_for_timeout(ms)
            print(f"  +{ms}ms:", await page.evaluate(PROBE))
        print("-- transform 제거 --")
        await page.evaluate("() => { const el = document.getElementById('naverMap'); el.style.transform = ''; }")
        for ms in (60, 300, 800, 1600):
            await page.wait_for_timeout(ms)
            print(f"  +{ms}ms:", await page.evaluate(PROBE))
        await ctx.close()
        await browser.close()


asyncio.run(main())
