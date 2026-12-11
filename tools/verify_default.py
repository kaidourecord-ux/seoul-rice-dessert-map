#!/usr/bin/env python3
"""v18 기본 화면 승격 검증 (로컬/라이브 공용)

- 기본 주소(쿼리 없음)에서 v18 화면이 그대로 뜨는지
- 기존 ?design=v18 주소도 같은 화면인지
- 모바일(390px) 라이트/다크, 데스크톱(1280px) 콘솔 오류 0건인지
- 네이버(기본) 지도, 검색(군자), 지역 필터, 폐업·수정 제보 모달 동작
- 확인용 스크린샷 저장

사용 예:
  python3 tools/verify_default.py http://127.0.0.1:8765/index.html shots/v18-default local
  python3 tools/verify_default.py https://kaidourecord-ux.github.io/seoul-rice-dessert-map/ shots/v18-default live

작업 환경의 chromium은 시스템 라이브러리가 빠져 있어 아래처럼 로컬에 풀어 둔 lib 루트를
LD_LIBRARY_PATH로 넘겨야 실행됩니다(2026-12-11 기준).
  LD_LIBRARY_PATH=/workspace/tmp/root/usr/lib/x86_64-linux-gnu:/workspace/tmp/root/lib/x86_64-linux-gnu \
    python3 tools/verify_default.py <URL> shots/v18-default <tag>

로컬(http://127.0.0.1)에서는 네이버 지도 도메인 인증이 안 되어 구글 지도로 자동 전환되고
(콘솔 401 1건), 네이버 모드·콘솔 0건 확인은 라이브 주소에서 해야 합니다.
"""

import json
import sys
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/index.html"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots/v18-default")
TAG = sys.argv[3] if len(sys.argv) > 3 else "local"
OUT.mkdir(parents=True, exist_ok=True)

PHONE = {"width": 390, "height": 844}
DESK = {"width": 1280, "height": 900}
UA_MOBILE = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")


def url_with(query: str) -> str:
    base = BASE.split("#")[0]
    if not query:
        return base
    sep = "&" if "?" in base else "?"
    return base + sep + query


async def open_page(browser, vp, theme, mobile, query=""):
    ctx = await browser.new_context(
        viewport=vp, device_scale_factor=2, is_mobile=mobile, has_touch=mobile,
        user_agent=UA_MOBILE if mobile else None,
    )
    page = await ctx.new_page()
    await page.add_init_script(
        "try{localStorage.setItem('rice_theme_v1','%s');}catch(e){}" % theme
    )
    logs = []
    page.on("console", lambda m: logs.append((m.type, m.text)))
    page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))
    await page.goto(url_with(query), wait_until="load")
    await page.wait_for_timeout(4200)   # 지도 타일 + 첫 fitBounds 대기
    return ctx, page, logs


STATE_JS = """() => {
  const root = document.documentElement;
  const mapBox = document.getElementById('mapViewport').getBoundingClientRect();
  const title = document.querySelector('.title-area h1');
  const tcs = getComputedStyle(title);
  const modeOn = document.querySelector('.mode-switch .mode-btn.on');
  return {
    designAttr: root.getAttribute('data-design'),
    searchGone: !document.querySelector('.v18-only'),
    mapTop: Math.round(mapBox.top),
    mapHeight: Math.round(mapBox.height),
    total: document.getElementById('totalCount').textContent,
    filtered: document.getElementById('filteredLabel').textContent,
    rows: document.querySelectorAll('#shopList .shop-row').length,
    groupHeads: [...document.querySelectorAll('#shopList .group-head')].slice(0, 4)
                  .map(g => g.textContent.trim()),
    rowIcons: [...document.querySelectorAll('#shopList .row-ico')].slice(0, 3).map(e => e.textContent),
    gfTags: [...document.querySelectorAll('#shopList .gf-tag')].slice(0, 4).map(e => e.textContent),
    searchBarVisible: (() => { const el = document.querySelector('.search-bar');
                               return !!el && getComputedStyle(el).display !== 'none'; })(),
    legendBtnVisible: (() => { const el = document.getElementById('legendBtn');
                               return !!el && getComputedStyle(el).display !== 'none'; })(),
    legendShown: getComputedStyle(document.querySelector('.legend')).display,
    titleFont: tcs.fontFamily + ' / ' + tcs.fontWeight,
    gowunLoaded: document.fonts.check('700 22px "Gowun Batang"'),
    pretendardLoaded: document.fonts.check('400 14px Pretendard Variable'),
    themeColor: document.querySelector('meta[name=theme-color]').content,
    bg: getComputedStyle(root).getPropertyValue('--bg').trim(),
    warm: getComputedStyle(root).getPropertyValue('--warm').trim(),
    card: getComputedStyle(root).getPropertyValue('--card').trim(),
    theme: root.getAttribute('data-theme'),
    mapMode: (typeof mapMode !== 'undefined') ? mapMode : null,
    modeBtnOn: modeOn ? modeOn.textContent.trim() : null,
    naverMapClass: document.getElementById('naverMap').className,
    naverMapVisible: getComputedStyle(document.getElementById('naverMap')).display !== 'none',
    naverError: !!window.__naverAuthFailed,
    leafletMaxBounds: (typeof map !== 'undefined' && map && map.options && map.options.maxBounds) ? 'set' : 'none',
    naverMaxBounds: (typeof naverMap !== 'undefined' && naverMap) ? (() => {
        try { return String(naverMap.getOptions('maxBounds') ? 'set' : 'none'); } catch (e) { return 'unknown'; }
      })() : null,
    tileFilter: (() => { const t = document.querySelector('#map .leaflet-tile-pane');
                         return t ? getComputedStyle(t).filter : null; })(),
    detailTitle: (document.querySelector('.detail-title') || {}).textContent,
    detailBadges: [...document.querySelectorAll('.detail-badges .badge')].map(b => b.textContent.trim()),
    detailMeta: (document.querySelector('.detail-meta') || {}).textContent,
    mapLinks: [...document.querySelectorAll('.map-links a')].map(a => a.textContent.trim()),
    editBtn: !!document.getElementById('editReportBtn'),
    firstRow: (document.querySelector('#shopList .shop-row') || {}).innerText,
  };
}"""


async def shot(page, name):
    p = OUT / name
    await page.screenshot(path=str(p), full_page=False)
    return str(p)


async def main():
    report = {}
    shots = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(args=["--force-device-scale-factor=2"])

        for label, vp, theme, mobile in [
            ("phone-light", PHONE, "light", True),
            ("phone-dark", PHONE, "dark", True),
            ("desktop-light", DESK, "light", False),
        ]:
            ctx, page, logs = await open_page(browser, vp, theme, mobile)
            info = await page.evaluate(STATE_JS)
            shots.append(await shot(page, f"{TAG}-{label}-1-top.png"))

            await page.evaluate("document.querySelector('.list-box').scrollIntoView({block:'start'})")
            await page.wait_for_timeout(600)
            shots.append(await shot(page, f"{TAG}-{label}-2-list.png"))
            await page.evaluate("document.querySelector('.detail-box').scrollIntoView({block:'start'})")
            await page.wait_for_timeout(500)
            shots.append(await shot(page, f"{TAG}-{label}-3-detail.png"))

            inter = {}
            if label == "phone-light":
                # 검색
                await page.fill("#shopSearch", "군자")
                await page.wait_for_timeout(800)
                inter["search_군자"] = await page.evaluate(
                    "() => ({label: document.getElementById('filteredLabel').textContent, "
                    "rows: document.querySelectorAll('#shopList .shop-row').length, "
                    "first: (document.querySelector('#shopList .shop-row')||{}).innerText})")
                shots.append(await shot(page, f"{TAG}-search-gunja.png"))
                await page.click("#searchClear")
                await page.wait_for_timeout(600)
                inter["search_cleared"] = await page.evaluate(
                    "() => ({label: document.getElementById('filteredLabel').textContent, "
                    "rows: document.querySelectorAll('#shopList .shop-row').length})")
                # 지역 필터
                await page.click('#areaFilters .chip[data-area="경기·인천"]')
                await page.wait_for_timeout(1300)
                inter["area_경기인천"] = await page.evaluate(
                    "() => ({label: document.getElementById('filteredLabel').textContent, "
                    "groups: document.querySelectorAll('#shopList .group-head').length, "
                    "mapTitle: document.getElementById('mapTitle').textContent})")
                await page.click('#areaFilters .chip[data-area="서울"]')
                await page.wait_for_timeout(1200)
                inter["area_서울"] = await page.evaluate(
                    "() => ({label: document.getElementById('filteredLabel').textContent, "
                    "regionRowHidden: document.getElementById('regionRow').hidden})")
                shots.append(await shot(page, f"{TAG}-area-seoul.png"))
                await page.click('#areaFilters .chip[data-area="all"]')
                await page.wait_for_timeout(900)
                # 목록 행 → 상세
                await page.evaluate("document.querySelectorAll('#shopList .shop-row')[3].click()")
                await page.wait_for_timeout(1200)
                inter["row_click_detail"] = await page.evaluate(
                    "() => (document.querySelector('.detail-title')||{}).textContent")
                # 폐업·수정 제보 모달
                await page.click("#editReportBtn")
                await page.wait_for_timeout(600)
                inter["edit_modal"] = await page.evaluate(
                    "() => ({open: !document.getElementById('editModal').hidden, "
                    "name: document.getElementById('editPlaceName').textContent, "
                    "meta: document.getElementById('editPlaceMeta').textContent, "
                    "addr: document.getElementById('editPlaceAddr').textContent})")
                shots.append(await shot(page, f"{TAG}-edit-modal.png"))
                await page.click("#editModalClose")
                await page.wait_for_timeout(300)
                # 범례 접기/펼치기
                inter["legend_before"] = await page.evaluate(
                    "() => getComputedStyle(document.querySelector('.legend')).display")
                await page.click("#legendBtn")
                await page.wait_for_timeout(400)
                inter["legend_after"] = await page.evaluate(
                    "() => getComputedStyle(document.querySelector('.legend')).display")
                await page.click("#legendBtn")
                # 다크 전환
                await page.click("#themeBtn")
                await page.wait_for_timeout(900)
                inter["dark_after_toggle"] = await page.evaluate(
                    "() => ({theme: document.documentElement.getAttribute('data-theme'), "
                    "bg: getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(), "
                    "themeColor: document.querySelector('meta[name=theme-color]').content})")
                shots.append(await shot(page, f"{TAG}-toggle-dark.png"))

            info["interactions"] = inter
            info["console_errors"] = [l for l in logs if l[0] in ("error", "pageerror")]
            info["console_warnings"] = [l for l in logs if l[0] == "warning"]
            report[label] = info
            await ctx.close()

        # 기존 ?design=v18 주소도 같은 화면인지 (모바일 라이트)
        ctx, page, logs = await open_page(browser, PHONE, "light", True, "design=v18")
        info = await page.evaluate(STATE_JS)
        info["console_errors"] = [l for l in logs if l[0] in ("error", "pageerror")]
        report["phone-light?design=v18"] = info
        shots.append(await shot(page, f"{TAG}-phone-light-design-param.png"))
        await ctx.close()

        await browser.close()

    # 비교 요약: 기본 주소와 ?design=v18 이 같은지
    base = report["phone-light"]
    param = report["phone-light?design=v18"]
    keys = ["bg", "warm", "mapTop", "rows", "titleFont", "total", "mapMode", "themeColor"]
    report["compare_default_vs_param"] = {k: [base.get(k), param.get(k)] for k in keys}
    report["shots"] = shots

    outp = OUT / f"{TAG}-report.json"
    outp.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved:", outp)
    for k, v in report.items():
        if not isinstance(v, dict) or "rows" not in v:
            continue
        print(k, "| rows:", v.get("rows"), "| mapMode:", v.get("mapMode"), "| errors:", len(v.get("console_errors") or []),
              "| bg:", v.get("bg"), "| mapTop:", v.get("mapTop"))
        for ik, iv in (v.get("interactions") or {}).items():
            print("   ", ik, "=", json.dumps(iv, ensure_ascii=False)[:240])


asyncio.run(main())
