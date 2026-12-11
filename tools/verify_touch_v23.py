#!/usr/bin/env python3
"""쌀디저트 지도 v23 — 두 손가락 상하좌우 이동 · 핀치 줌 · 한 손가락 스크롤 검증

확인 항목 (네이버·구글·기본 3모드)
 ① 한 손가락 세로 스와이프 → 페이지 스크롤 O, 지도 중심 불변
 ② 한 손가락 가로 스와이프 → 지도 중심 불변
 ③ 두 손가락 좌/우/상/하 이동 → 위도·경도가 실제로 그 방향으로 이동, 페이지 스크롤 불변
 ④ 두 손가락 핀치 → 확대/축소
 ⑤ 한 손가락 먼저 → 두 번째 손가락 추가 → 두 손가락 이동 (실제 폰과 같은 순서)
 ⑥ 두 손가락 뒤 바로 한 손가락 스크롤 복귀
 ⑦ ＋/－ 버튼, 핀 터치 → 말풍선/상세 카드, 콘솔 오류 0건

사용 예:
  LD_LIBRARY_PATH=/workspace/tmp/root/usr/lib/x86_64-linux-gnu:/workspace/tmp/root/lib/x86_64-linux-gnu \
    python3 tools/verify_touch_v23.py https://kaidourecord-ux.github.io/seoul-rice-dessert-map/ shots/touch-v23 live
"""
import asyncio
import json
import sys
from pathlib import Path
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899/index.html"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots/touch-v23")
TAG = sys.argv[3] if len(sys.argv) > 3 else "local"
MODES = (sys.argv[4].split(",") if len(sys.argv) > 4 else ["naver", "google", "osm"])
OUT.mkdir(parents=True, exist_ok=True)

PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

STATE_JS = """() => {
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const active = (nv && !nv.classList.contains('map-engine-hidden')) ? nv : lf;
  const c = (active && active.dataset.center) ? active.dataset.center.split(',').map(Number) : null;
  return {
    scrollY: Math.round(window.scrollY),
    lat: c ? c[0] : null,
    lng: c ? c[1] : null,
    zoom: active ? active.dataset.zoom : null,
    naive_zoom: nv ? nv.dataset.zoom : null,
    engine: (nv && !nv.classList.contains('map-engine-hidden')) ? 'naver' : 'leaflet',
    touch_action: active ? getComputedStyle(active).touchAction : null,
    mode: Array.from(document.querySelectorAll('#mapModeSwitch .mode-btn')).filter(b => b.classList.contains('on')).map(b => b.dataset.mode)[0],
    detailText: (document.getElementById('detailBox') || {}).textContent ? document.getElementById('detailBox').textContent.trim().slice(0, 30) : '',
    popup: !!document.querySelector('.ni-card, .leaflet-popup'),
  };
}"""


async def state(page):
    return await page.evaluate(STATE_JS)


async def map_rect(page):
    return await page.evaluate(
        "() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
        "return {x: b.left + b.width / 2, y: b.top + b.height / 2, top: b.top, h: b.height, left: b.left, w: b.width}; }")


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def two_finger_drag(cdp, cx, cy, dx, dy, gap=45, steps=14, settle=900):
    """두 손가락을 함께 (dx, dy)만큼 이동"""
    a = (cx - gap, cy)
    b = (cx + gap, cy)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                "touchPoints": [pt(a[0], a[1], 0), pt(b[0], b[1], 1)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(a[0] + dx * f, a[1] + dy * f, 0), pt(b[0] + dx * f, b[1] + dy * f, 1)]})
        await asyncio.sleep(0.02)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page_wait(settle)


async def page_wait(ms):
    await asyncio.sleep(ms / 1000)


async def sequential_two_finger(cdp, cx, cy, dx, dy, gap=45, steps=12, settle=900):
    """한 손가락 먼저 → 두 번째 손가락 추가 → 함께 이동 (실제 폰과 같은 순서)"""
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                "touchPoints": [pt(cx - gap, cy, 0)]})
    await asyncio.sleep(0.06)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
        pt(cx - gap, cy, 0), pt(cx + gap, cy, 1)]})
    await asyncio.sleep(0.06)
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx - gap + dx * f, cy + dy * f, 0), pt(cx + gap + dx * f, cy + dy * f, 1)]})
        await asyncio.sleep(0.02)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page_wait(settle)


async def pinch(cdp, cx, cy, delta, steps=14, settle=1200):
    """두 손가락을 delta만큼 양쪽으로 벌림(양수=확대, 음수=축소) — 손가락이 엇갈리지 않는 범위에서"""
    a0 = cx - 90
    b0 = cx + 90
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                "touchPoints": [pt(a0, cy, 0), pt(b0, cy, 1)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(a0 - delta * f, cy, 0), pt(b0 + delta * f, cy, 1)]})
        await asyncio.sleep(0.02)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page_wait(settle)


async def one_finger_swipe(cdp, cx, cy, dx=0, dy=-220, steps=14, settle=900):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(cx, cy, 0)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx + dx * f, cy + dy * f, 0)]})
        await asyncio.sleep(0.02)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page_wait(settle)


async def set_mode(page, mode):
    await page.evaluate(
        "m => { const b = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]'); if (b) b.click(); }",
        mode)
    await page.wait_for_timeout(2600)


async def tap_pin(page, cdp):
    # 확대된 화면이면 ‘전체’로 되돌려 핀이 보이게
    try:
        await page.click("#fitBtn")
        await page.wait_for_timeout(2200)
    except Exception:
        pass
    info = await page.evaluate("""() => {
      const vp = document.getElementById('mapViewport').getBoundingClientRect();
      for (const s of ['.shop-pin', '.leaflet-marker-icon']) {
        const els = Array.from(document.querySelectorAll(s)).filter(e => {
          const r = e.getBoundingClientRect();
          return r.width > 0 && r.height > 0 && r.top > vp.top + 8 && r.bottom < vp.bottom - 8
                 && r.left > vp.left + 8 && r.right < vp.right - 8;
        });
        if (els.length) {
          const r = els[Math.floor(els.length / 2)].getBoundingClientRect();
          return {kind: s, x: r.left + r.width / 2, y: r.top + r.height / 2, count: els.length};
        }
      }
      return null;
    }""")
    if not info:
        return {"found": False}
    x, y = info["x"], info["y"]
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(x, y, 0)]})
    await asyncio.sleep(0.08)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page.wait_for_timeout(1800)
    s = await state(page)
    return {"found": True, "kind": info["kind"], "x": round(x), "y": round(y),
            "popup": s["popup"], "detail": bool(s["detailText"]), "detailText": s["detailText"]}


def moved(a, b, axis, min_delta=0.004):
    if a is None or b is None:
        return False, None
    d = b - a
    if axis == "lat":
        return abs(d) > min_delta, round(d, 5)
    return abs(d) > min_delta, round(d, 5)


async def run_mode(page, cdp, mode):
    res = {"mode": mode}
    await set_mode(page, mode)
    base = await state(page)
    res["engine"] = base["engine"]
    res["active_mode"] = base["mode"]
    res["touch_action"] = base["touch_action"]
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(400)
    r = await map_rect(page)

    # ① 한 손가락 세로 스와이프
    s0 = await state(page)
    await one_finger_swipe(cdp, r["x"], r["y"] + 60, dy=-220)
    s1 = await state(page)
    res["one_finger_vertical"] = {
        "scrollY_before": s0["scrollY"], "scrollY_after": s1["scrollY"],
        "page_scrolled": s1["scrollY"] - s0["scrollY"] > 40,
        "lat_before": s0["lat"], "lat_after": s1["lat"],
        "lng_before": s0["lng"], "lng_after": s1["lng"],
        "center_unchanged": abs((s1["lat"] or 0) - (s0["lat"] or 0)) < 1e-6
                            and abs((s1["lng"] or 0) - (s0["lng"] or 0)) < 1e-6,
    }

    # ② 한 손가락 가로 스와이프 (지도는 그대로)
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    s2a = await state(page)
    await one_finger_swipe(cdp, r["x"] + 90, r["y"], dx=-170, dy=0)
    s2b = await state(page)
    res["one_finger_horizontal"] = {
        "lat_same": abs((s2b["lat"] or 0) - (s2a["lat"] or 0)) < 1e-6,
        "lng_same": abs((s2b["lng"] or 0) - (s2a["lng"] or 0)) < 1e-6,
    }

    # ③ 두 손가락 상하좌우 이동
    pans = {}
    for name, (dx, dy), axis in [
        ("right", (120, 0), "lng"),
        ("left", (-120, 0), "lng"),
        ("down", (0, 110), "lat"),
        ("up", (0, -110), "lat"),
    ]:
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(300)
        r = await map_rect(page)
        before = await state(page)
        await two_finger_drag(cdp, r["x"], r["y"] + 20, dx, dy)
        after = await state(page)
        ok_axis, d_axis = moved(before["lat"] if axis == "lat" else before["lng"],
                                after["lat"] if axis == "lat" else after["lng"], axis)
        # 이동한 축의 방향 확인 (손가락이 오른쪽 → 지도는 서쪽으로 = 경도 감소)
        sign_ok = None
        if d_axis is not None:
            if name == "right":
                sign_ok = d_axis < 0
            elif name == "left":
                sign_ok = d_axis > 0
            elif name == "down":
                sign_ok = d_axis > 0
            elif name == "up":
                sign_ok = d_axis < 0
        other_before = before["lng"] if axis == "lat" else before["lat"]
        other_after = after["lng"] if axis == "lat" else after["lat"]
        other_d = None if (other_before is None or other_after is None) else round(other_after - other_before, 5)
        pans[name] = {
            "before": [before["lat"], before["lng"]], "after": [after["lat"], after["lng"]],
            "delta_axis": d_axis, "moved": ok_axis, "direction_ok": sign_ok,
            "other_delta": other_d, "other_stable": other_d is not None and abs(other_d) < 0.02,
            "scrollY_before": before["scrollY"], "scrollY_after": after["scrollY"],
            "page_stayed": abs(after["scrollY"] - before["scrollY"]) < 2,
        }
    res["two_finger_pan"] = pans

    # ④ 핀치 확대/축소
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    z0 = (await state(page))["zoom"]
    await pinch(cdp, r["x"], r["y"], 80)
    z1 = (await state(page))["zoom"]
    await pinch(cdp, r["x"], r["y"], -70)
    z2 = (await state(page))["zoom"]
    res["pinch"] = {"zoom_before": z0, "zoom_after_out": z1, "zoom_after_in": z2,
                    "zoom_in_ok": z0 is not None and z1 is not None and float(z1) > float(z0),
                    "zoom_out_ok": z2 is not None and z1 is not None and float(z2) < float(z1)}
    await page.screenshot(path=str(OUT / f"{TAG}-{mode}-1-after-pinch.png"))

    # ⑤ 한 손가락 → 두 번째 손가락 추가
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    b5 = await state(page)
    await sequential_two_finger(cdp, r["x"], r["y"] + 20, 110, 0)
    a5 = await state(page)
    ok5, d5 = moved(b5["lng"], a5["lng"], "lng")
    res["sequential_two_finger"] = {"before": [b5["lat"], b5["lng"]], "after": [a5["lat"], a5["lng"]],
                                    "lng_delta": d5, "moved": ok5,
                                    "scrollY_before": b5["scrollY"], "scrollY_after": a5["scrollY"],
                                    "page_stayed": abs(a5["scrollY"] - b5["scrollY"]) < 2}

    # ⑥ 두 손가락 뒤 바로 한 손가락 스크롤
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    b6 = await state(page)
    await one_finger_swipe(cdp, r["x"], r["y"] + 60, dy=-220)
    a6 = await state(page)
    res["scroll_after_gesture"] = {"scrollY": a6["scrollY"], "page_scrolled": a6["scrollY"] > 40,
                                   "center_unchanged": abs((a6["lat"] or 0) - (b6["lat"] or 0)) < 1e-6}

    # ⑦ 버튼·핀
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    zb = (await state(page))["zoom"]
    await page.click("#zoomInBtn")
    await page.wait_for_timeout(1300)
    zp = (await state(page))["zoom"]
    await page.click("#zoomOutBtn")
    await page.wait_for_timeout(1300)
    zm = (await state(page))["zoom"]
    res["zoom_buttons"] = {"before": zb, "after_plus": zp, "after_minus": zm,
                           "plus_changed": zb is not None and zp is not None and float(zp) != float(zb),
                           "minus_changed": zp is not None and zm is not None and float(zm) != float(zp)}
    res["pin_tap"] = await tap_pin(page, cdp)
    await page.screenshot(path=str(OUT / f"{TAG}-{mode}-2-final.png"))
    return res


async def main():
    report = {"tag": TAG, "url": URL, "modes": {}, "notes": []}
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        logs = []
        page.on("console", lambda m: logs.append((m.type, m.text[:300])))
        page.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:300])))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            gone = await page.evaluate("() => !document.getElementById('splash') && !document.documentElement.classList.contains('splash-lock')")
            if gone:
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(2800)
        cdp = await ctx.new_cdp_session(page)
        report["cache"] = await page.evaluate("async () => { const r = await fetch('./sw.js', {cache:'no-store'}); const t = await r.text(); const m = t.match(/rice-map-v\\d+/); return m ? m[0] : null; }")
        report["overflow_x"] = await page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
        for mode in MODES:
            report["modes"][mode] = await run_mode(page, cdp, mode)
        errs = [l for l in logs if l[0] in ("error", "pageerror")]
        report["console_errors"] = errs
        report["console_error_count"] = len(errs)
        await ctx.close()
        await browser.close()

    (OUT / f"{TAG}-v23-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


asyncio.run(main())
