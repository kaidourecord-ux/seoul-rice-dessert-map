#!/usr/bin/env python3
"""최종 확인: 첫 진입 스플래시 · 가게 수 76곳 · 상단 배너 · 안내 문구/aria가 그대로인지"""
import asyncio, json
from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

STATE = """() => ({
  splashAtLoad: !!document.getElementById('splash'),
  total: (document.getElementById('totalCount') || {}).textContent || null,
  banner: (() => { const h = document.querySelector('header.hero-banner'); return h ? getComputedStyle(h).backgroundImage.slice(0, 60) : null; })(),
  filters: Array.from(document.querySelectorAll('#areaFilters .chip')).slice(0, 5).map(c => c.textContent.trim()),
  shops: document.querySelectorAll('#shopList .shop-item, #shopList .shop').length,
  hint: (document.getElementById('mapHint') || {}).textContent || null,
  swCache: null,
})"""


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        logs = []
        p.on("console", lambda m: logs.append((m.type, m.text[:200])))
        p.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:200])))
        await p.goto(URL, wait_until="domcontentloaded")
        await p.wait_for_timeout(700)
        first = await p.evaluate(STATE)
        for _ in range(60):
            if await p.evaluate("()=>!document.getElementById('splash')"):
                break
            await p.wait_for_timeout(200)
        await p.wait_for_timeout(2500)
        after = await p.evaluate(STATE)
        cache = await p.evaluate("async () => { const ks = await caches.keys(); return ks; }")
        reg = await p.evaluate("async () => { const r = await navigator.serviceWorker.getRegistration(); return r && r.active ? r.active.scriptURL : null; }")
        print(json.dumps({"atLoad": first, "after": after, "cacheKeys": cache, "sw": reg,
                          "errors": [l for l in logs if l[0] in ("error", "pageerror")]},
                         ensure_ascii=False, indent=1))
        await b.close()

asyncio.run(main())
