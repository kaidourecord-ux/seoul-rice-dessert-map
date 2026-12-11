#!/usr/bin/env python3
"""쌀디저트 지도 v26 — ‘지도 이동’ 버튼 토글 방식 검증

 ① 기본(스크롤 모드): 한 손가락 스와이프로 페이지가 스크롤되고 지도 중심은 그대로,
    핀 터치 → 말풍선/상세 카드 정상, 지도 SDK 옵션은 draggable/pinchZoom 꺼짐
 ② ‘지도 이동’ 버튼 ON: touch-action none, 각 지도 순정 draggable/pinchZoom 켜짐,
    한 손가락으로 지도 이동·두 손가락 핀치 확대가 되고 페이지는 스크롤되지 않음
 ③ 버튼 다시 클릭 → 스크롤 모드 복귀 (옵션 꺼짐·스크롤 다시 동작)
 ④ 스플래시가 다시 나타나지 않음(#splash 없음)·콘솔 오류 0건·가게 수 유지

사용 예:
  python3 tools/verify_v26.py --local shots/v26-local local
  python3 tools/verify_v26.py https://kaidourecord-ux.github.io/seoul-rice-dessert-map/ shots/v26-live live
"""
import asyncio
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright

arg = sys.argv[1] if len(sys.argv) > 1 else "--local"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots/v26")
TAG = sys.argv[3] if len(sys.argv) > 3 else "local"
MODES = (sys.argv[4].split(",") if len(sys.argv) > 4 else ["naver", "google", "osm"])
OUT.mkdir(parents=True, exist_ok=True)

server = None
if arg == "--local":
    ROOT = Path(__file__).resolve().parent.parent
    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    handler.log_message = lambda *a, **k: None
    server = ThreadingHTTPServer(("127.0.0.1", 8901), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    URL = "http://127.0.0.1:8901/index.html"
else:
    URL = arg

PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

STATE_JS = """() => {
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const naverOn = nv && !nv.classList.contains('map-engine-hidden');
  const active = naverOn ? nv : lf;
  const vp = document.getElementById('mapViewport');
  let lat = null, lng = null, zoom = null;
  try {
    if (naverOn && naverMap) { const c = naverMap.getCenter(); lat = c.lat(); lng = c.lng(); zoom = naverMap.getZoom(); }
    else if (map) { const c = map.getCenter(); lat = c.lat; lng = c.lng; zoom = map.getZoom(); }
  } catch (e) {}
  const btn = document.getElementById('moveBtn');
  let nvOpt = null;
  try { if (naverMap) { const o = naverMap.getOptions(); nvOpt = {draggable: o.draggable, pinchZoom: o.pinchZoom}; } } catch (e) {}
  let lfOpt = null;
  try { if (map) { lfOpt = {dragging: map.dragging.enabled(), touchZoom: map.touchZoom.enabled()}; } } catch (e) {}
  return {
    scrollY: Math.round(window.scrollY),
    lat: lat,
    lng: lng,
    zoom: zoom == null ? null : String(zoom),
    engine: naverOn ? 'naver' : 'leaflet',
    mode: Array.from(document.querySelectorAll('#mapModeSwitch .mode-btn')).filter(b => b.classList.contains('on')).map(b => b.dataset.mode)[0],
    detailText: (document.getElementById('detailBox') || {}).textContent ? document.getElementById('detailBox').textContent.trim().slice(0, 30) : '',
    popup: !!document.querySelector('.ni-card, .leaflet-popup'),
    splash: !!document.getElementById('splash'),
    splashLock: document.documentElement.classList.contains('splash-lock'),
    vpTouchAction: getComputedStyle(vp).touchAction,
    engTouchAction: getComputedStyle(active).touchAction,
    moveOn: !!(btn && btn.classList.contains('on')),
    movePressed: btn ? btn.getAttribute('aria-pressed') : null,
    moveLabel: btn ? btn.innerText.replace(/\\s+/g, ' ').trim() : null,
    moveBg: btn ? getComputedStyle(btn).backgroundColor : null,
    vpClass: vp.className,
    naverOpt: nvOpt,
    leafletOpt: lfOpt,
    scales: document.querySelectorAll('.map-scale-layer').length,
  };
}"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def state(page):
    return await page.evaluate(STATE_JS)


async def map_rect(page):
    return await page.evaluate(
        "() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
        "return {x: b.left + b.width / 2, y: b.top + b.height / 2, top: b.top}; }")


async def wait(ms):
    await asyncio.sleep(ms / 1000)


async def one_finger_swipe(cdp, cx, cy, dx=0, dy=-220, steps=14, settle=900):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(cx, cy, 0)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx + dx * f, cy + dy * f, 0)]})
        await wait(20)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(settle)


async def one_finger_drag(cdp, cx, cy, dx=0, dy=-160, steps=14, settle=900):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(cx, cy, 0)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx + dx * f, cy + dy * f, 0)]})
        await wait(20)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(settle)


async def pinch(cdp, cx, cy, delta, steps=22, gap0=45, settle=1200):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                               "touchPoints": [pt(cx - gap0, cy, 0), pt(cx + gap0, cy, 1)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx - gap0 - delta * f, cy, 0), pt(cx + gap0 + delta * f, cy, 1)]})
        await wait(22)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(settle)


async def set_mode(page, mode):
    await page.evaluate(
        "m => { const b = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]'); if (b) b.click(); }",
        mode)
    await page.wait_for_timeout(2800)


async def tap_move_btn(page):
    await page.evaluate("() => document.getElementById('moveBtn').click()")
    await page.wait_for_timeout(700)


async def tap_pin(page, cdp):
    info = await page.evaluate("""() => {
      const vp = document.getElementById('mapViewport').getBoundingClientRect();
      for (const s of ['.shop-pin', '.leaflet-marker-icon', '.cluster-badge']) {
        const els = Array.from(document.querySelectorAll(s)).filter(e => {
          const r = e.getBoundingClientRect();
          return r.width > 0 && r.height > 0 && r.top > vp.top + 12 && r.bottom < vp.bottom - 12
                 && r.left > vp.left + 12 && r.right < vp.right - 12;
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
    await wait(70)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page.wait_for_timeout(1600)
    s = await state(page)
    return {"found": True, "kind": info["kind"], "popup": s["popup"],
            "detail": bool(s["detailText"]), "detailText": s["detailText"]}


def delta(a, b):
    if a is None or b is None:
        return None
    return round(b - a, 5)


async def in_view(page):
    await page.evaluate("() => { const v = document.getElementById('mapViewport'); v.scrollIntoView({block: 'center'}); }")
    await page.wait_for_timeout(500)


async def run_mode(page, cdp, mode, phase=None):
    def mark(p):
        if phase is not None:
            phase[0] = p
    res = {"mode": mode}
    await set_mode(page, mode)
    mark(mode + ":scroll")
    await in_view(page)
    base = await state(page)
    res["engine"] = base["engine"]
    res["active_mode"] = base["mode"]
    res["scale_layer_removed"] = base["scales"] == 0
    res["splash_absent_start"] = not base["splash"]

    # ---- ① 스크롤 모드 (기본) ----
    if base["moveOn"]:
        await tap_move_btn(page)
        await in_view(page)
    s0 = await state(page)
    r = await map_rect(page)
    await one_finger_swipe(cdp, r["x"], r["y"] + 40, dy=-200)
    s1 = await state(page)
    res["scroll_mode"] = {
        "moveOn": s0["moveOn"], "aria_pressed": s0["movePressed"], "label": s0["moveLabel"],
        "vp_touch_action": s0["vpTouchAction"],
        "eng_touch_action": s0["engTouchAction"],
        "naver_opt": s0["naverOpt"], "leaflet_opt": s0["leafletOpt"],
        "opt_off": ((s0["naverOpt"] or {}).get("draggable") is False and (s0["naverOpt"] or {}).get("pinchZoom") is False)
                   if s0["engine"] == "naver" else
                   ((s0["leafletOpt"] or {}).get("dragging") is False and (s0["leafletOpt"] or {}).get("touchZoom") is False),
        "scrollY_before": s0["scrollY"], "scrollY_after": s1["scrollY"],
        "page_scrolled": s1["scrollY"] - s0["scrollY"] > 40,
        "center_delta": [delta(s0["lat"], s1["lat"]), delta(s0["lng"], s1["lng"])],
        "center_unchanged": abs((delta(s0["lat"], s1["lat"]) or 0)) < 0.01
                            and abs((delta(s0["lng"], s1["lng"]) or 0)) < 0.01,
        "zoom_stable": s0["zoom"] == s1["zoom"],
    }

    # 핀 터치 (스크롤 모드에서도 말풍선·상세 카드가 열려야 함)
    await in_view(page)
    await page.evaluate("() => { try { fitFilteredBounds(false); } catch (e) {} }")
    await page.wait_for_timeout(2200)
    mark(mode + ":pin")
    res["pin_tap_scroll_mode"] = await tap_pin(page, cdp)

    # ---- ② ‘지도 이동’ 버튼 ON ----
    await in_view(page)
    await page.evaluate("window.scrollTo(0, document.getElementById('mapViewport').getBoundingClientRect().top + window.scrollY - 40)")
    await page.wait_for_timeout(400)
    mark(mode + ":move-on")
    await tap_move_btn(page)
    m0 = await state(page)
    r = await map_rect(page)
    await one_finger_drag(cdp, r["x"], r["y"] + 40, dy=-150)
    m1 = await state(page)
    mark(mode + ":pinch")
    r = await map_rect(page)
    z_before = m1["zoom"]
    await pinch(cdp, r["x"], r["y"], 62, steps=22, gap0=42)
    m2 = await state(page)

    def f(v):
        try:
            return float(v)
        except Exception:
            return None

    res["move_mode"] = {
        "moveOn": m0["moveOn"], "aria_pressed": m0["movePressed"], "label": m0["moveLabel"],
        "bg": m0["moveBg"], "vp_class": m0["vpClass"],
        "vp_touch_action": m0["vpTouchAction"], "eng_touch_action": m0["engTouchAction"],
        "naver_opt": m0["naverOpt"], "leaflet_opt": m0["leafletOpt"],
        "opt_on": ((m0["naverOpt"] or {}).get("draggable") is True and (m0["naverOpt"] or {}).get("pinchZoom") is True)
                  if m0["engine"] == "naver" else
                  ((m0["leafletOpt"] or {}).get("dragging") is True and (m0["leafletOpt"] or {}).get("touchZoom") is True),
        "drag_center_delta": [delta(m0["lat"], m1["lat"]), delta(m0["lng"], m1["lng"])],
        "map_moved": (abs(delta(m0["lat"], m1["lat"]) or 0) > 0.005) or (abs(delta(m0["lng"], m1["lng"]) or 0) > 0.005),
        "page_stayed_during_drag": abs(m1["scrollY"] - m0["scrollY"]) <= 2,
        "zoom_before_pinch": z_before, "zoom_after_pinch": m2["zoom"],
        "pinch_changed": f(z_before) is not None and f(m2["zoom"]) is not None and f(m2["zoom"]) > f(z_before),
        "page_stayed_during_pinch": abs(m2["scrollY"] - m1["scrollY"]) <= 2,
        "splash_absent": not m2["splash"],
    }

    # ---- ③ 다시 눌러 스크롤 모드 복귀 ----
    mark(mode + ":back")
    await in_view(page)
    await tap_move_btn(page)
    b0 = await state(page)
    r = await map_rect(page)
    await one_finger_swipe(cdp, r["x"], r["y"] + 40, dy=-200)
    b1 = await state(page)
    res["back_to_scroll"] = {
        "moveOn": b0["moveOn"], "aria_pressed": b0["movePressed"], "label": b0["moveLabel"],
        "vp_touch_action": b0["vpTouchAction"],
        "naver_opt": b0["naverOpt"], "leaflet_opt": b0["leafletOpt"],
        "opt_off": ((b0["naverOpt"] or {}).get("draggable") is False and (b0["naverOpt"] or {}).get("pinchZoom") is False)
                   if b0["engine"] == "naver" else
                   ((b0["leafletOpt"] or {}).get("dragging") is False and (b0["leafletOpt"] or {}).get("touchZoom") is False),
        "page_scrolled_again": b1["scrollY"] - b0["scrollY"] > 40,
        "splash_absent": not b1["splash"],
    }
    return res


async def main():
    report = {"tag": TAG, "url": URL, "modes": {}}
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        logs = []
        phase = ["load"]
        page.on("console", lambda m: logs.append((phase[0], m.type, m.text[:300])))
        page.on("pageerror", lambda e: logs.append((phase[0], "pageerror", str(e)[:300])))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            gone = await page.evaluate("() => !document.getElementById('splash') && !document.documentElement.classList.contains('splash-lock')")
            if gone:
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(3000)
        cdp = await ctx.new_cdp_session(page)
        report["cache"] = await page.evaluate(
            "async () => { const r = await fetch('./sw.js', {cache:'no-store'}); const t = await r.text(); const m = t.match(/rice-map-v\\\\d+/); return m ? m[0] : null; }")
        report["places"] = await page.evaluate("() => (document.getElementById('filteredLabel')||{}).textContent || null")
        report["total"] = await page.evaluate("() => (document.getElementById('totalCount')||{}).textContent || null")
        report["rows"] = await page.evaluate("() => document.querySelectorAll('#shopList .shop-row').length")
        report["overflow_x"] = await page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
        report["header_title_visible"] = await page.evaluate(
            "() => { const t = document.getElementById('mapTitle'); return t ? {w: t.clientWidth, sw: t.scrollWidth, text: t.innerText} : null; }")

        # 스크롤 모드 화면 (전송용)
        await in_view(page)
        await page.screenshot(path=str(OUT / "send-12-scroll-mode.png"))
        for mode in MODES:
            report["modes"][mode] = await run_mode(page, cdp, mode, phase)
            if mode == "naver":
                # ‘지도 이동’ 켠 화면 (전송용) — 강조된 버튼이 보이게
                await set_mode(page, "naver")
                await in_view(page)
                if not (await state(page))["moveOn"]:
                    await tap_move_btn(page)
                await page.evaluate("() => { const v = document.getElementById('modeNotice'); if (v) v.hidden = true; }")
                await page.wait_for_timeout(300)
                await page.screenshot(path=str(OUT / "send-13-move-mode.png"))

        errs = [l for l in logs if l[1] in ("error", "pageerror")]
        report["console_errors"] = errs
        report["console_error_count"] = len(errs)
        final = await state(page)
        report["final"] = {"splash": final["splash"], "splashLock": final["splashLock"],
                           "rows": report["rows"], "places": report["places"]}
        await ctx.close()
        await browser.close()

    (OUT / f"{TAG}-v26-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {m: {
        "engine": v["engine"],
        "scale_layer_removed": v["scale_layer_removed"],
        "scroll": {k: v["scroll_mode"][k] for k in ("moveOn", "vp_touch_action", "opt_off", "page_scrolled", "center_unchanged", "zoom_stable", "label")},
        "pin_tap": v["pin_tap_scroll_mode"],
        "move": {k: v["move_mode"][k] for k in ("moveOn", "vp_touch_action", "opt_on", "map_moved", "page_stayed_during_drag", "pinch_changed", "page_stayed_during_pinch", "splash_absent", "label")},
        "back": {k: v["back_to_scroll"][k] for k in ("moveOn", "vp_touch_action", "opt_off", "page_scrolled_again", "splash_absent")},
    } for m, v in report["modes"].items()}
    print(json.dumps({"cache": report["cache"], "places": report["places"], "total": report["total"],
                      "rows": report["rows"], "overflow_x": report["overflow_x"],
                      "header_title": report["header_title_visible"],
                      "console_error_count": report["console_error_count"],
                      "console_errors": report["console_errors"][:6], "final": report["final"],
                      "modes": summary}, ensure_ascii=False, indent=2))


asyncio.run(main())
