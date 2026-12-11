#!/usr/bin/env python3
"""네이버 지도가 직접 건 setZoom/setCenter를 유지하는지 확인 (SDK 자체 동작 진단)"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

PROBE = """() => {
  let z = null, c = null, bounds = null;
  try {
    z = naverMap.getZoom();
    c = [naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)];
    const b = naverMap.getBounds();
    bounds = [b.getSW().lat().toFixed(3), b.getSW().lng().toFixed(3), b.getNE().lat().toFixed(3), b.getNE().lng().toFixed(3)];
  } catch (e) { return {err: String(e)}; }
  const el = document.getElementById('naverMap');
  return {z, c, bounds, size: [el.clientWidth, el.clientHeight], mapView: [mapView.lat.toFixed(4), mapView.lng.toFixed(4), mapView.zoom]};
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
        print("init:", await page.evaluate(PROBE))
        for z in (7, 8):
            await page.evaluate(f"() => {{ naverMap.setZoom({z}); naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969)); return true; }}")
            await page.wait_for_timeout(80)
            print(f"after setZoom({z}):", await page.evaluate(PROBE))
            await page.wait_for_timeout(1500)
            print(f"  +1.5s:", await page.evaluate(PROBE))
        # setCenter만 (줌 그대로)
        await page.evaluate("() => { naverMap.setCenter(new naver.maps.LatLng(37.5, 127.0)); return true; }")
        await page.wait_for_timeout(80)
        print("after setCenter(37.5,127.0):", await page.evaluate(PROBE))
        await page.wait_for_timeout(1500)
        print("  +1.5s:", await page.evaluate(PROBE))
        await ctx.close()
        await browser.close()


asyncio.run(main())
