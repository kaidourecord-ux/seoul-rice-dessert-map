#!/usr/bin/env python3
"""네이버 타일 전환(tileTransition) 켜면 줌 단계 이동 때 빈 화면이 사라지는지"""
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
  return {imgs: imgs.length, loaded, z: naverMap.getZoom(),
          tr: (document.getElementById('mapScaleLayer').style.transform || '').slice(0, 24)};
}"""

OUT = "/workspace/work/rice-map/shots/touch-v25-diag/"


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
        print("before:", await page.evaluate(PROBE))
        print("tileTransition now:", await page.evaluate("() => { try { return naverMap.getOptions('tileTransition'); } catch (e) { return String(e); } }"))
        await page.evaluate("() => { try { naverMap.setOptions({tileTransition: true}); } catch (e) { console.log('err', e); } }")
        await page.wait_for_timeout(150)
        print("tileTransition after:", await page.evaluate("() => { try { return naverMap.getOptions('tileTransition'); } catch (e) { return String(e); } }"))
        # 줌 단계 점프 후 타일 상태
        await page.evaluate("() => naverMap.setZoom(7)")
        for i in range(8):
            await page.wait_for_timeout(60)
            p = await page.evaluate(PROBE)
            print("  ", i, p)
            if i in (0, 1, 2, 4):
                await page.screenshot(path=OUT + f"transition-{i}.png")
        await ctx.close()
        await browser.close()


asyncio.run(main())
