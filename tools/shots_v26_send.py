#!/usr/bin/env python3
"""v26 전송용 화면 2장 — ① 스크롤 모드 ② ‘지도 이동’ 모드 (같은 시야로)"""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
OUT = Path(__file__).resolve().parent.parent / "shots" / "send"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        await p.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            if await p.evaluate("() => !document.getElementById('splash')"):
                break
            await p.wait_for_timeout(200)
        await p.wait_for_timeout(3500)
        # 같은 시야로: 전국 보기 + 지도를 화면 위쪽에
        await p.evaluate("""() => {
          const card = document.querySelector('.map-card');
          window.scrollTo(0, card.getBoundingClientRect().top + window.scrollY - 8);
        }""")
        await p.wait_for_timeout(500)
        await p.evaluate("() => { try { fitFilteredBounds(false); } catch (e) {} }")
        await p.wait_for_timeout(2800)
        await p.evaluate("() => { const n = document.getElementById('modeNotice'); if (n) n.hidden = true; }")
        await p.wait_for_timeout(500)
        await p.screenshot(path=str(OUT / "12-v26-scroll-mode.png"))

        await p.evaluate("() => document.getElementById('moveBtn').click()")
        await p.wait_for_timeout(900)
        await p.screenshot(path=str(OUT / "13-v26-move-mode.png"))
        await b.close()


asyncio.run(main())
