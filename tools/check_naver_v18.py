#!/usr/bin/env python3
"""라이브 ?design=v18 — 기본(네이버) 지도 모드 점검 + 스크린샷"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/?design=v18"
OUT = Path("shots/v18-preview/live")
OUT.mkdir(parents=True, exist_ok=True)


async def main():
    res = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for theme in ("light", "dark"):
            ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                      is_mobile=True, has_touch=True,
                                      user_agent=("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                                                  "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36"))
            page = await ctx.new_page()
            logs = []
            page.on("console", lambda m: logs.append((m.type, m.text)))
            page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))
            await page.add_init_script("try{localStorage.setItem('rice_theme_v1','%s');localStorage.removeItem('rice_mapmode_v1');}catch(e){}" % theme)
            await page.goto(URL, wait_until="load")
            await page.wait_for_timeout(6500)
            info = await page.evaluate("""() => {
              const nv = document.getElementById('naverMap');
              const lf = document.getElementById('map');
              return {
                mapMode: (typeof mapMode !== 'undefined') ? mapMode : null,
                naverMapCreated: (typeof naverMap !== 'undefined') && !!naverMap,
                naverAuthFailed: !!window.__naverAuthFailed,
                hidden: {naver: nv.classList.contains('map-engine-hidden'), leaflet: lf.classList.contains('map-engine-hidden')},
                naverDarkClass: nv.className,
                naverMaxBounds: (() => { try { const o = naverMap.getOptions ? naverMap.getOptions('maxBounds') : null; return o ? 'set' : 'none'; } catch(e) { return 'err:' + e.message; } })(),
                noticeShown: (() => { const n=document.getElementById('modeNotice'); return n && !n.hidden ? n.textContent : ''; })(),
                mapTop: Math.round(document.getElementById('mapViewport').getBoundingClientRect().top),
              };
            }""")
            await page.screenshot(path=str(OUT / f"live-naver-{theme}-phone.png"))
            info["console_errors"] = [l for l in logs if l[0] in ("error", "pageerror")]
            res[theme] = info
            await ctx.close()
        await b.close()
    (OUT / "live-naver-report.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


asyncio.run(main())
