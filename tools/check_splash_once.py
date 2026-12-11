import asyncio, json
from playwright.async_api import async_playwright
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        await p.goto("https://kaidourecord-ux.github.io/seoul-rice-dessert-map/", wait_until="domcontentloaded")
        seen = []
        for i in range(40):
            s = await p.evaluate("""() => ({splash: !!document.getElementById('splash'),
                lock: document.documentElement.classList.contains('splash-lock')})""")
            seen.append((i, s["splash"], s["lock"]))
            if not s["splash"] and i > 2:
                break
            await p.wait_for_timeout(150)
        print(json.dumps(seen, ensure_ascii=False))
        await b.close()
asyncio.run(main())
