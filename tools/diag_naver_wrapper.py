#!/usr/bin/env python3
"""네이버 지도 컨테이너를 감싼 래퍼에 transform을 걸면 SDK가 반응하는지"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

SETUP = """() => {
  const nv = document.getElementById('naverMap');
  const wrap = document.createElement('div');
  wrap.id = 'mapScaleTest';
  wrap.style.cssText = 'position:absolute;inset:0;transform-origin:0 0;z-index:0;';
  nv.parentNode.insertBefore(wrap, nv);
  wrap.appendChild(nv);
  nv.style.position = 'absolute';
  nv.style.inset = '0';
  try { naverMap.refresh(); } catch (e) {}
  return {wrapped: !!document.getElementById('mapScaleTest'), parent: nv.parentNode.id};
}"""

STEP = """(arg) => {
  const [scale, thenCenter] = arg;
  const wrap = document.getElementById('mapScaleTest');
  if (scale === null) { wrap.style.transform = ''; }
  else { wrap.style.transform = 'translate3d(180px,236px,0) scale(' + scale + ') translate3d(-180px,-236px,0)'; }
  return true;
}"""

PROBE = """() => {
  const nv = document.getElementById('naverMap');
  return {z: naverMap.getZoom(),
          c: [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)],
          rect: [Math.round(nv.getBoundingClientRect().width), Math.round(nv.getBoundingClientRect().height)],
          client: [nv.clientWidth, nv.clientHeight]};
}"""


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        page.on("pageerror", lambda e: print("PAGEERROR", str(e)[:300]))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(80):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(4000)
        print("setup:", await page.evaluate(SETUP))
        await page.wait_for_timeout(400)
        await page.evaluate("() => { naverMap.setZoom(6); naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969)); }")
        await page.wait_for_timeout(600)
        print("base:", await page.evaluate(PROBE))
        # 래퍼에 배율을 걸고, 그 상태에서 setCenter 연타 후 배율 제거 (실제 제스처 순서와 같게)
        await page.evaluate(STEP, [1.17])
        await page.wait_for_timeout(120)
        print("scaled:", await page.evaluate(PROBE))
        await page.evaluate("() => { naverMap.setZoom(7); }")
        for i in range(15):
            await page.evaluate("() => naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969))")
            await asyncio.sleep(0.03)
        print("after setCenter loop:", await page.evaluate(PROBE))
        await page.evaluate(STEP, [None])
        await page.evaluate("() => naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969))")
        await page.wait_for_timeout(300)
        print("after unscale:", await page.evaluate(PROBE))
        await page.wait_for_timeout(800)
        print("+1.1s:", await page.evaluate(PROBE))
        await ctx.close()
        await browser.close()


asyncio.run(main())
