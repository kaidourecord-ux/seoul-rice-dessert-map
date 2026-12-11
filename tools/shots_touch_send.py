#!/usr/bin/env python3
"""확인용 스크린샷 (네이버 지도 기본 화면, 390x844)
 - 07-touch-1-before-scroll.png / 07-touch-2-after-one-finger-scroll.png : 한 손가락으로 지도 위를 문질렀을 때 페이지가 스크롤되는지
 - 08-touch-3-pinch-and-pin.png : 두 손가락으로 확대한 뒤 핀을 눌러 말풍선·상세 카드가 열리는지
"""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")
OUT = Path("shots/send")


async def on_swipe(cdp, x, y, dy=-220, steps=14):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
        {"x": x, "y": y, "id": 0, "radiusX": 8, "radiusY": 8, "force": 1}]})
    for s in range(1, steps + 1):
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            {"x": x, "y": y + dy * s / steps, "id": 0, "radiusX": 8, "radiusY": 8, "force": 1}]})
        await asyncio.sleep(0.03)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


async def pinch(cdp, r, spread=70, steps=12):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
        {"x": r["x"] - 40, "y": r["y"], "id": 0, "radiusX": 8, "radiusY": 8, "force": 1},
        {"x": r["x"] + 40, "y": r["y"], "id": 1, "radiusX": 8, "radiusY": 8, "force": 1}]})
    for s in range(1, steps + 1):
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            {"x": r["x"] - 40 - spread * s / steps, "y": r["y"], "id": 0, "radiusX": 8, "radiusY": 8, "force": 1},
            {"x": r["x"] + 40 + spread * s / steps, "y": r["y"], "id": 1, "radiusX": 8, "radiusY": 8, "force": 1}]})
        await asyncio.sleep(0.03)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        await p.goto(URL, wait_until="domcontentloaded")
        for _ in range(60):
            if await p.evaluate("()=>!document.getElementById('splash')"):
                break
            await p.wait_for_timeout(200)
        await p.wait_for_timeout(3000)
        cdp = await ctx.new_cdp_session(p)

        # ① 한 손가락 스크롤
        await p.evaluate("()=>window.scrollTo(0,0)")
        await p.wait_for_timeout(500)
        await p.screenshot(path=str(OUT / "07-touch-1-before-scroll.png"))
        r = await p.evaluate("()=>{const b=document.getElementById('mapViewport').getBoundingClientRect();return{x:b.left+b.width/2,y:b.top+b.height/2}}")
        await on_swipe(cdp, r["x"], r["y"] + 60)
        await p.wait_for_timeout(900)
        print("scrollY", await p.evaluate("()=>Math.round(window.scrollY)"))
        await p.screenshot(path=str(OUT / "07-touch-2-after-one-finger-scroll.png"))

        # ② 두 손가락 확대 → 핀 선택
        await p.evaluate("()=>window.scrollTo(0,0)")
        await p.wait_for_timeout(400)
        r = await p.evaluate("()=>{const b=document.getElementById('mapViewport').getBoundingClientRect();return{x:b.left+b.width/2,y:b.top+b.height/2}}")
        await pinch(cdp, r)
        await p.wait_for_timeout(5000)
        print("zoom", await p.evaluate("()=>document.getElementById('naverMap').dataset.zoom"))
        pin = await p.evaluate("""()=>{const vp=document.getElementById('mapViewport').getBoundingClientRect();
          const els=Array.from(document.querySelectorAll('.shop-pin')).map(e=>e.getBoundingClientRect())
            .filter(x=>x.width>0&&x.top>vp.top+80&&x.bottom<vp.bottom-60&&x.left>vp.left+60&&x.right<vp.right-60);
          const c=els[Math.floor(els.length/2)];return c?{x:c.left+c.width/2,y:c.top+c.height/2,n:els.length}:null}""")
        print("pin", pin)
        if pin:
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
                {"x": pin["x"], "y": pin["y"], "id": 0, "radiusX": 5, "radiusY": 5, "force": 1}]})
            await asyncio.sleep(0.08)
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            await p.wait_for_timeout(2500)
        print("popup", await p.evaluate("()=>!!document.querySelector('.ni-card')"))
        await p.wait_for_timeout(2500)
        # 지도 카드가 화면 위쪽에 오도록 살짝 스크롤(손가락으로)
        for _ in range(3):
            y = await p.evaluate("()=>Math.round(window.scrollY)")
            if y >= 120:
                break
            await on_swipe(cdp, 195, 560, dy=-140, steps=10)
            await p.wait_for_timeout(600)
        await p.wait_for_timeout(2500)
        print("final", await p.evaluate("()=>({y:Math.round(window.scrollY), vs:window.visualViewport.scale, mapL:Math.round(document.getElementById('mapViewport').getBoundingClientRect().left)})"))
        await p.screenshot(path=str(OUT / "08-touch-3-pinch-and-pin.png"))
        await b.close()

asyncio.run(main())
