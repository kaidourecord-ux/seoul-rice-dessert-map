#!/usr/bin/env python3
"""쌀디저트 지도 v24 — 두 손가락 핀치 부드러움 개선 패치 검증

v23 검사에 다음을 더한다.
  · 부드러움: 줌이 단계(0.5/0.25/1)로 튀지 않고 연속값으로 움직이는가
    - 기본(Leaflet) 모드에서 제스처 중 기록된 줌 값에 0.5 배수가 아닌 값이 있는가
  · 프레임당 1회: 짧은 시간에 몰아 보낸 touchmove(버스트)에서 지도 반영 횟수가
    이벤트 수보다 훨씬 적은가(requestAnimationFrame으로 프레임당 1회)
  · 네이버: 정수 줌만 사용하고, 한 번에 1단계씩 오르내리는가

사용 예:
  LD_LIBRARY_PATH=/workspace/tmp/root/usr/lib/x86_64-linux-gnu:/workspace/tmp/root/lib/x86_64-linux-gnu \
    python3 tools/verify_touch_v24.py https://kaidourecord-ux.github.io/seoul-rice-dessert-map/ shots/touch-v24-live live
  python3 tools/verify_touch_v24.py --local shots/touch-v24-local local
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
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots/touch-v24")
TAG = sys.argv[3] if len(sys.argv) > 3 else "local"
MODES = (sys.argv[4].split(",") if len(sys.argv) > 4 else ["naver", "google", "osm"])
OUT.mkdir(parents=True, exist_ok=True)

server = None
if arg == "--local":
    ROOT = Path(__file__).resolve().parent.parent
    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    handler.log_message = lambda *a, **k: None
    server = ThreadingHTTPServer(("127.0.0.1", 8899), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    URL = "http://127.0.0.1:8899/index.html"
else:
    URL = arg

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
    engine: (nv && !nv.classList.contains('map-engine-hidden')) ? 'naver' : 'leaflet',
    mode: Array.from(document.querySelectorAll('#mapModeSwitch .mode-btn')).filter(b => b.classList.contains('on')).map(b => b.dataset.mode)[0],
    detailText: (document.getElementById('detailBox') || {}).textContent ? document.getElementById('detailBox').textContent.trim().slice(0, 30) : '',
    popup: !!document.querySelector('.ni-card, .leaflet-popup'),
  };
}"""

# 지도 반영(dataset.zoom / dataset.center 갱신) 시각과 값을 기록
RECORDER = """() => {
  window.__rec = [];
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const watch = el => {
    if (!el) return;
    new MutationObserver(muts => {
      const z = el.dataset.zoom, c = el.dataset.center;
      window.__rec.push({t: performance.now(), z: z, c: c, id: el.id});
    }).observe(el, {attributes: true, attributeFilter: ['data-zoom', 'data-center']});
  };
  watch(nv); watch(lf);
  return true;
}"""


async def state(page):
    return await page.evaluate(STATE_JS)


async def map_rect(page):
    return await page.evaluate(
        "() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
        "return {x: b.left + b.width / 2, y: b.top + b.height / 2}; }")


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def wait(ms):
    await asyncio.sleep(ms / 1000)


async def two_finger_drag(cdp, cx, cy, dx, dy, gap=45, steps=14, settle=900):
    a = (cx - gap, cy)
    b = (cx + gap, cy)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                "touchPoints": [pt(a[0], a[1], 0), pt(b[0], b[1], 1)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(a[0] + dx * f, a[1] + dy * f, 0), pt(b[0] + dx * f, b[1] + dy * f, 1)]})
        await wait(20)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(settle)


async def sequential_two_finger(cdp, cx, cy, dx, dy, gap=45, steps=12, settle=900):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(cx - gap, cy, 0)]})
    await wait(60)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
        pt(cx - gap, cy, 0), pt(cx + gap, cy, 1)]})
    await wait(60)
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx - gap + dx * f, cy + dy * f, 0), pt(cx + gap + dx * f, cy + dy * f, 1)]})
        await wait(20)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(settle)


async def pinch(cdp, cx, cy, delta, steps=14, settle=1200, gap0=90):
    a0 = cx - gap0
    b0 = cx + gap0
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                "touchPoints": [pt(a0, cy, 0), pt(b0, cy, 1)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(a0 - delta * f, cy, 0), pt(b0 + delta * f, cy, 1)]})
        await wait(20)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(settle)


async def pinch_burst(cdp, cx, cy, delta, n=90, gap0=90):
    """한 프레임 안에 몰아 보내는 touchmove — 이벤트 수(n)와 지도 반영 횟수를 비교하기 위한 테스트"""
    a0 = cx - gap0
    b0 = cx + gap0
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                                "touchPoints": [pt(a0, cy, 0), pt(b0, cy, 1)]})
    for s in range(1, n + 1):
        f = s / n
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(a0 - delta * f, cy, 0), pt(b0 + delta * f, cy, 1)]})
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(1200)


async def one_finger_swipe(cdp, cx, cy, dx=0, dy=-220, steps=14, settle=900):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(cx, cy, 0)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx + dx * f, cy + dy * f, 0)]})
        await wait(20)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(settle)


async def set_mode(page, mode):
    await page.evaluate(
        "m => { const b = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]'); if (b) b.click(); }",
        mode)
    await page.wait_for_timeout(2600)


async def tap_pin(page, cdp):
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
    await wait(80)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page.wait_for_timeout(1800)
    s = await state(page)
    return {"found": True, "kind": info["kind"], "x": round(x), "y": round(y),
            "popup": s["popup"], "detail": bool(s["detailText"]), "detailText": s["detailText"]}


def moved(a, b, min_delta=0.004):
    if a is None or b is None:
        return False, None
    d = b - a
    return abs(d) > min_delta, round(d, 5)


async def zoom_samples(page):
    rec = await page.evaluate("() => window.__rec.splice(0, window.__rec.length)")
    out, seen = [], set()
    for r in rec:
        z = r["z"]
        if z is None or z in seen:
            continue
        seen.add(z)
        out.append({"t": round(r["t"]), "z": z})
    return out


async def run_mode(page, cdp, mode):
    res = {"mode": mode}
    await set_mode(page, mode)
    base = await state(page)
    res["engine"] = base["engine"]
    res["active_mode"] = base["mode"]
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(400)
    r = await map_rect(page)

    # ① 한 손가락 세로 스와이프 → 페이지 스크롤, 지도 그대로
    s0 = await state(page)
    await one_finger_swipe(cdp, r["x"], r["y"] + 60, dy=-220)
    s1 = await state(page)
    res["one_finger_vertical"] = {
        "scrollY_before": s0["scrollY"], "scrollY_after": s1["scrollY"],
        "page_scrolled": s1["scrollY"] - s0["scrollY"] > 40,
        "center_unchanged": abs((s1["lat"] or 0) - (s0["lat"] or 0)) < 1e-6
                            and abs((s1["lng"] or 0) - (s0["lng"] or 0)) < 1e-6,
    }

    # ② 두 손가락 상하좌우 이동
    pans = {}
    for name, (dx, dy) in [("right", (120, 0)), ("left", (-120, 0)), ("down", (0, 110)), ("up", (0, -110))]:
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(300)
        r = await map_rect(page)
        before = await state(page)
        await two_finger_drag(cdp, r["x"], r["y"] + 20, dx, dy)
        after = await state(page)
        axis = "lng" if dx else "lat"
        ok_axis, d_axis = moved(before[axis], after[axis])
        sign_ok = None
        if d_axis is not None:
            sign_ok = {"right": d_axis < 0, "left": d_axis > 0,
                       "down": d_axis > 0, "up": d_axis < 0}[name]
        other = "lat" if axis == "lng" else "lng"
        other_d = None if (before[other] is None or after[other] is None) else round(after[other] - before[other], 5)
        pans[name] = {
            "before": [before["lat"], before["lng"]], "after": [after["lat"], after["lng"]],
            "delta_axis": d_axis, "moved": ok_axis, "direction_ok": sign_ok,
            "other_delta": other_d, "other_stable": other_d is not None and abs(other_d) < 0.02,
            "page_stayed": abs(after["scrollY"] - before["scrollY"]) < 2,
        }
    res["two_finger_pan"] = pans

    # ③ 핀치 확대/축소 — 제스처 중 반영된 줌 값 기록 (연속성 검사)
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    await zoom_samples(page)
    z0 = (await state(page))["zoom"]
    await pinch(cdp, r["x"], r["y"], 80, steps=24, settle=1200)
    z1 = (await state(page))["zoom"]
    zs_in = await zoom_samples(page)
    await pinch(cdp, r["x"], r["y"], -70, steps=24, settle=1200)
    z2 = (await state(page))["zoom"]
    zs_out = await zoom_samples(page)
    res["pinch"] = {
        "zoom_before": z0, "zoom_after_in": z1, "zoom_after_out": z2,
        "zoom_in_ok": z0 is not None and z1 is not None and float(z1) > float(z0),
        "zoom_out_ok": z2 is not None and z1 is not None and float(z2) < float(z1),
    }
    for label, zs in (("zoom_values_in", zs_in), ("zoom_values_out", zs_out)):
        vals = [float(z["z"]) for z in zs if z["z"] is not None]
        frac = [v for v in vals if abs(v * 2 - round(v * 2)) > 0.01]   # 0.5 배수가 아닌 값
        steps1 = [round(b - a, 3) for a, b in zip(vals, vals[1:])]
        res[label] = {
            "count": len(vals), "values": [round(v, 2) for v in vals][:24],
            "non_half_values": [round(v, 2) for v in frac][:12],
            "step_sizes": steps1[:20],
            "max_step": max([abs(s) for s in steps1], default=None),
        }
    res["smooth"] = {
        "leaflet_fractional_zoom_seen": (res["engine"] == "leaflet" and len(res["zoom_values_in"]["non_half_values"]) > 0) or None,
        "naver_integer_zoom_only": all(float(z["z"]) == round(float(z["z"])) for z in (zs_in + zs_out) if z["z"] is not None),
    }
    await page.screenshot(path=str(OUT / f"{TAG}-{mode}-1-after-pinch.png"))

    # ④ 버스트: 한 프레임 안에 몰아 보낸 touchmove 수 대비 지도 반영 횟수
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    await zoom_samples(page)
    zb = (await state(page))["zoom"]
    await pinch_burst(cdp, r["x"], r["y"], 60, n=90)
    zs_burst = await zoom_samples(page)
    za = (await state(page))["zoom"]
    res["burst_raf"] = {
        "touchmove_events": 90, "map_updates": len(zs_burst),
        "first_update_ms": zs_burst[0]["t"] if zs_burst else None,
        "zoom_before": zb, "zoom_after": za,
        "updates_far_below_events": len(zs_burst) < 30,
    }

    # ⑤ 한 손가락 → 두 번째 손가락 추가
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    b5 = await state(page)
    await sequential_two_finger(cdp, r["x"], r["y"] + 20, 110, 0)
    a5 = await state(page)
    ok5, d5 = moved(b5["lng"], a5["lng"])
    res["sequential_two_finger"] = {"lng_delta": d5, "moved": ok5,
                                    "page_stayed": abs(a5["scrollY"] - b5["scrollY"]) < 2}

    # ⑥ 두 손가락 뒤 한 손가락 스크롤 복귀
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    b6 = await state(page)
    await one_finger_swipe(cdp, r["x"], r["y"] + 60, dy=-220)
    a6 = await state(page)
    res["scroll_after_gesture"] = {"scrollY": a6["scrollY"], "page_scrolled": a6["scrollY"] > 40,
                                   "center_unchanged": abs((a6["lat"] or 0) - (b6["lat"] or 0)) < 1e-6}

    # ⑦ ＋/－ 버튼, 핀 터치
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
                           "plus_changed": zb is not None and zp is not None and float(zp) > float(zb),
                           "minus_changed": zp is not None and zm is not None and float(zm) < float(zp)}
    res["pin_tap"] = await tap_pin(page, cdp)
    await page.screenshot(path=str(OUT / f"{TAG}-{mode}-2-final.png"))
    return res


async def main():
    report = {"tag": TAG, "url": URL, "modes": {}}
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
        report["places"] = await page.evaluate("() => (document.getElementById('filteredLabel')||{}).textContent || null")
        report["rows"] = await page.evaluate("() => document.querySelectorAll('#shopList .shop-row').length")
        report["overflow_x"] = await page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
        await page.evaluate(RECORDER)
        for mode in MODES:
            report["modes"][mode] = await run_mode(page, cdp, mode)
        errs = [l for l in logs if l[0] in ("error", "pageerror")]
        report["console_errors"] = errs
        report["console_error_count"] = len(errs)
        await ctx.close()
        await browser.close()

    (OUT / f"{TAG}-v24-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


asyncio.run(main())
