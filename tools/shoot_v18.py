#!/usr/bin/env python3
"""?design=v18 미리보기 스크린샷 + 동작 점검 (로컬/라이브 공용)

사용 예:
  python3 tools/shoot_v18.py http://127.0.0.1:8765/index.html shots/v18-preview/local
  python3 tools/shoot_v18.py https://kaidourecord-ux.github.io/seoul-rice-dessert-map/ shots/v18-preview/live
"""
import json
import sys
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/index.html"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots/v18-preview")
TAG = sys.argv[3] if len(sys.argv) > 3 else "local"
OUT.mkdir(parents=True, exist_ok=True)

PHONE = {"width": 390, "height": 844}
DESK = {"width": 1280, "height": 900}


def url_with(design: bool, theme: str) -> str:
    base = BASE.split("#")[0]
    sep = "&" if "?" in base else "?"
    q = []
    if design:
        q.append("design=v18")
    return base + (sep + "&".join(q) if q else "")


async def prepare(page, theme: str, design: bool):
    await page.add_init_script(
        "try{localStorage.setItem('rice_theme_v1','%s');localStorage.setItem('rice_mapmode_v1','google');}catch(e){}" % theme
    )
    logs = []
    page.on("console", lambda m: logs.append((m.type, m.text)))
    page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))
    await page.goto(url_with(design, theme), wait_until="load")
    await page.wait_for_timeout(3800)  # 지도 타일 + 첫 fitBounds 대기
    return logs


async def shot(page, name):
    p = OUT / name
    await page.screenshot(path=str(p), full_page=False)
    return p


async def main():
    report = {}
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(args=["--force-device-scale-factor=2"])

        # ---------- v18: 모바일 라이트 / 다크, 데스크톱 라이트 ----------
        for label, vp, theme, mobile in [
            ("v18-phone-light", PHONE, "light", True),
            ("v18-phone-dark", PHONE, "dark", True),
            ("v18-desktop-light", DESK, "light", False),
            ("v18-desktop-dark", DESK, "dark", False),
        ]:
            ctx = await browser.new_context(viewport=vp, device_scale_factor=2,
                                            is_mobile=mobile, has_touch=mobile,
                                            user_agent=("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                                                        "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36"
                                                        if mobile else None))
            page = await ctx.new_page()
            logs = await prepare(page, theme, True)
            await shot(page, f"{TAG}-{label}-1-top.png")
            info = await page.evaluate(
                """() => {
                  const v = document.getElementById('mapViewport').getBoundingClientRect();
                  const h1 = document.querySelector('.title-area h1');
                  const cs = getComputedStyle(h1);
                  return {
                    design: document.documentElement.getAttribute('data-design'),
                    mapTop: Math.round(v.top),
                    mapHeight: Math.round(v.height),
                    total: document.getElementById('totalCount').textContent,
                    filtered: document.getElementById('filteredLabel').textContent,
                    rows: document.querySelectorAll('#shopList .shop-row').length,
                    groups: [...document.querySelectorAll('#shopList .group-head')].map(g => g.textContent.trim()),
                    titleFont: cs.fontFamily + ' / ' + cs.fontWeight,
                    bodyFont: getComputedStyle(document.body).fontFamily,
                    gowunLoaded: document.fonts.check('700 22px "Gowun Batang"'),
                    gowunStatus: [...new Set([...document.fonts].filter(f => f.family.includes('Gowun')).map(f => f.family + ':' + f.weight + ':' + f.status))],
                    themeColor: document.querySelector('meta[name=theme-color]').content,
                    bg: getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(),
                    card: getComputedStyle(document.documentElement).getPropertyValue('--card').trim(),
                    tileFilter: getComputedStyle(document.querySelector('#map .leaflet-tile-pane')).filter,
                    legendShown: getComputedStyle(document.querySelector('.legend')).display,
                    modeSwitchLeft: document.querySelector('.mode-switch').getBoundingClientRect().left,
                    gfTags: [...document.querySelectorAll('#shopList .gf-tag')].slice(0,4).map(t=>t.textContent),
                    firstRow: (document.querySelector('#shopList .shop-row')||{}).innerText,
                    mapZoom: (typeof map !== 'undefined' && map) ? map.getZoom() : null,
                    mapBounds: (typeof map !== 'undefined' && map) ? (()=>{const b=map.getBounds();return [b.getSouth().toFixed(2), b.getWest().toFixed(2), b.getNorth().toFixed(2), b.getEast().toFixed(2)];})() : null,
                    maxBounds: (typeof map !== 'undefined' && map && map.options && map.options.maxBounds) ? 'set' : 'none',
                    maxBoundsViscosity: (typeof map !== 'undefined' && map && map.options) ? map.options.maxBoundsViscosity : null,
                  };
                }"""
            )
            # 스크롤해서 목록·상세 카드 화면
            await page.evaluate("document.querySelector('.list-box').scrollIntoView({block:'start'})")
            await page.wait_for_timeout(600)
            await shot(page, f"{TAG}-{label}-2-list.png")
            await page.evaluate("document.querySelector('.detail-box').scrollIntoView({block:'start'})")
            await page.wait_for_timeout(500)
            await shot(page, f"{TAG}-{label}-3-detail.png")

            # 상호작용 점검 (라이트 모바일에서만 자세히)
            inter = {}
            if label == "v18-phone-light":
                # 1) 검색
                await page.fill("#shopSearch", "군자")
                await page.wait_for_timeout(700)
                inter["search_군자"] = await page.evaluate(
                    "() => ({label: document.getElementById('filteredLabel').textContent, rows: document.querySelectorAll('#shopList .shop-row').length, first: (document.querySelector('#shopList .shop-row')||{}).innerText})"
                )
                await shot(page, f"{TAG}-search-gunja.png")
                await page.click("#searchClear")
                await page.wait_for_timeout(500)
                inter["search_cleared"] = await page.evaluate(
                    "() => ({label: document.getElementById('filteredLabel').textContent, rows: document.querySelectorAll('#shopList .shop-row').length})"
                )
                # 2) 목록 행 선택 → 상세 반영
                await page.evaluate("document.querySelectorAll('#shopList .shop-row')[3].click()")
                await page.wait_for_timeout(1200)
                inter["row_click_detail"] = await page.evaluate(
                    "() => (document.querySelector('.detail-title')||{}).textContent"
                )
                # 3) 지역 탭
                await page.click('#areaFilters .chip[data-area="경기·인천"]')
                await page.wait_for_timeout(1400)
                inter["area_gyeonggi"] = await page.evaluate(
                    "() => ({label: document.getElementById('filteredLabel').textContent, groups: document.querySelectorAll('#shopList .group-head').length, mapTitle: document.getElementById('mapTitle').textContent})"
                )
                await shot(page, f"{TAG}-area-gyeonggi.png")
                await page.click('#areaFilters .chip[data-area="서울"]')
                await page.wait_for_timeout(1200)
                inter["area_seoul"] = await page.evaluate(
                    "() => ({label: document.getElementById('filteredLabel').textContent, regionRowHidden: document.getElementById('regionRow').hidden})"
                )
                # 4) 디저트 칩
                await page.click('#typeFilters .chip[data-type="케이크"]')
                await page.wait_for_timeout(1000)
                inter["type_cake"] = await page.evaluate(
                    "() => document.getElementById('filteredLabel').textContent"
                )
                await page.click('#typeFilters .chip[data-type="all"]')
                await page.wait_for_timeout(800)
                # 5) 범례 접기/펼치기
                inter["legend_before"] = await page.evaluate("() => getComputedStyle(document.querySelector('.legend')).display")
                await page.click("#legendBtn")
                await page.wait_for_timeout(400)
                inter["legend_after"] = await page.evaluate("() => getComputedStyle(document.querySelector('.legend')).display")
                await shot(page, f"{TAG}-legend-open.png")
                await page.click("#legendBtn")
                # 6) 다크 전환
                await page.click("#themeBtn")
                await page.wait_for_timeout(900)
                inter["dark_after_toggle"] = await page.evaluate(
                    "() => ({theme: document.documentElement.getAttribute('data-theme'), bg: getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(), themeColor: document.querySelector('meta[name=theme-color]').content, navDark: document.getElementById('naverMap').className})"
                )
                await shot(page, f"{TAG}-toggle-dark.png")
                # 7) 지도 3버튼 링크 (상세 카드)
                inter["map_links"] = await page.evaluate(
                    "() => [...document.querySelectorAll('.map-links a')].map(a => a.textContent + ' -> ' + a.getAttribute('href'))"
                )
                # 8) 폐업·수정 제보 모달
                await page.click("#editReportBtn")
                await page.wait_for_timeout(500)
                inter["edit_modal"] = await page.evaluate(
                    "() => ({open: !document.getElementById('editModal').hidden, name: document.getElementById('editPlaceName').textContent, meta: document.getElementById('editPlaceMeta').textContent, addr: document.getElementById('editPlaceAddr').textContent})"
                )
                await shot(page, f"{TAG}-edit-modal.png")
                await page.click("#editModalClose")
                await page.wait_for_timeout(300)
                # 9) 가게 제보 모달
                await page.click("#reportBtn")
                await page.wait_for_timeout(500)
                inter["report_modal"] = await page.evaluate("() => !document.getElementById('reportModal').hidden")
                await page.click("#modalClose")

            info["interactions"] = inter
            errs = [l for l in logs if l[0] in ("error", "pageerror")]
            warns = [l for l in logs if l[0] == "warning"]
            info["console_errors"] = errs
            info["console_warnings"] = warns
            report[label] = info
            await ctx.close()

        # ---------- v17 기준(회귀) 확인 ----------
        for label, vp, theme in [("v17-phone-light", PHONE, "light"), ("v17-phone-dark", PHONE, "dark")]:
            ctx = await browser.new_context(viewport=vp, device_scale_factor=2, is_mobile=True, has_touch=True,
                                            user_agent=("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                                                        "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36"))
            page = await ctx.new_page()
            logs = await prepare(page, theme, False)
            await shot(page, f"{TAG}-{label}-1-top.png")
            info = await page.evaluate(
                """() => ({
                  design: document.documentElement.getAttribute('data-design'),
                  searchVisible: !!document.querySelector('.search-bar') && getComputedStyle(document.querySelector('.search-bar')).display,
                  groups: document.querySelectorAll('#shopList .group-head').length,
                  rows: document.querySelectorAll('#shopList .shop-row').length,
                  rowTag: (document.querySelector('#shopList .status-tag')||{}).textContent,
                  legendShown: getComputedStyle(document.querySelector('.legend')).display,
                  total: document.getElementById('totalCount').textContent,
                  bg: getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(),
                  titleFont: getComputedStyle(document.querySelector('.title-area h1')).fontFamily,
                  bodyFont: getComputedStyle(document.body).fontFamily,
                  navDarkTileFilter: getComputedStyle(document.querySelector('#map .leaflet-tile-pane')).filter,
                })"""
            )
            await page.evaluate("document.querySelector('.list-box').scrollIntoView({block:'start'})")
            await page.wait_for_timeout(600)
            await shot(page, f"{TAG}-{label}-2-list.png")
            info["console_errors"] = [l for l in logs if l[0] in ("error", "pageerror")]
            report[label] = info
            await ctx.close()

        await browser.close()

    outp = OUT / f"{TAG}-report.json"
    outp.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved:", outp)
    for k, v in report.items():
        print(k, "| design:", v.get("design"), "| rows:", v.get("rows"), "| errors:", len(v.get("console_errors") or []))
        for ik, iv in (v.get("interactions") or {}).items():
            print("   ", ik, "=", json.dumps(iv, ensure_ascii=False)[:220])


asyncio.run(main())
