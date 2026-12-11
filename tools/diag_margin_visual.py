#!/usr/bin/env python3
"""핀치아웃(축소) 중 화면 가장자리가 비는 모습과, 단계 이동 시 타일 공백을 눈으로 비교"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

OUT = "/workspace/work/rice-map/shots/touch-v25-diag/"


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(80):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(4500)
        # 배율만 직접 걸어 축소 중 모습 확인
        for sc in (0.85, 0.7, 0.5):
            await page.evaluate("""(v) => {
              const l = document.getElementById('mapScaleLayer');
              l.style.transformOrigin = '0 0';
              l.style.transform = 'translate3d(180px,236px,0) scale(' + v + ') translate3d(-180px,-236px,0)';
            }""", sc)
            await page.wait_for_timeout(250)
            await page.screenshot(path=OUT + f"margin-scale-{str(sc).replace('.', '_')}.png")
        await page.evaluate("() => { document.getElementById('mapScaleLayer').style.transform = ''; }")
        await page.wait_for_timeout(300)
        # 핀치아웃 제스처 중 단계 이동 순간을 연속 촬영
        cdp = await ctx.new_cdp_session(page)
        r = await page.evaluate("() => { const b = document.getElementById('mapViewport').getBoundingClientRect(); return {x: b.left + b.width/2, y: b.top + b.height/2}; }")
        cx, cy = r["x"], r["y"]
        await page.evaluate("() => { naverMap.setZoom(8); }")
        await page.wait_for_timeout(3000)
        d0 = 80
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                   "touchPoints": [pt(cx - d0, cy, 0), pt(cx + d0, cy, 1)]})
        n = 0
        for s in range(1, 41):
            f = s / 40
            half = d0 - 50 * f
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                pt(cx - half, cy, 0), pt(cx + half, cy, 1)]})
            await asyncio.sleep(0.03)
            if s % 3 == 0:
                n += 1
                await page.screenshot(path=OUT + f"out-seq-{n:02d}.png")
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(800)
        await page.screenshot(path=OUT + "out-seq-end.png")
        print("done", n)
        await ctx.close()
        await browser.close()


asyncio.run(main())
