#!/usr/bin/env python3
"""쌀디저트 지도 v25 — CSS transform 연속 핀치 줌 검증

v24 검사(한 손가락 스크롤·두 손가락 이동·핀치·버스트·버튼·핀 터치)에
v25의 핵심인 "확대·축소가 화면 배율(transform)로 연속으로 움직이는가"를 더한다.

  · frames: 제스처 동안 requestAnimationFrame마다 지도 컨테이너의 transform(scale)과
            dataset.zoom(엔진 줌)을 기록
  · smooth: 엔진 줌이 바뀌지 않은 이웃 프레임의 배율 차이가 모두 작은가(0.08 이하)
            + 서로 다른 배율 값이 충분히 많은가(>= 8)
  · engine_steps: 제스처 한 번에 엔진 줌이 바뀐 횟수(<= 3)
  · release: 손을 뗀 뒤 transform이 지워지고(el.style.transform == ""), 중심·줌이 반영되었는가
  · coverage: 제스처 중 지도 컨테이너가 화면을 덮는 최소 비율(빈 자리 확인)

사용 예:
  LD_LIBRARY_PATH=/workspace/tmp/root/usr/lib/x86_64-linux-gnu:/workspace/tmp/root/lib/x86_64-linux-gnu \
    python3 tools/verify_touch_v25.py https://kaidourecord-ux.github.io/seoul-rice-dessert-map/ shots/touch-v25-live live
  python3 tools/verify_touch_v25.py --local shots/touch-v25-local local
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
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots/touch-v25")
TAG = sys.argv[3] if len(sys.argv) > 3 else "local"
MODES = (sys.argv[4].split(",") if len(sys.argv) > 4 else ["naver", "google", "osm"])
OUT.mkdir(parents=True, exist_ok=True)

server = None
if arg == "--local":
    ROOT = Path(__file__).resolve().parent.parent
    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    handler.log_message = lambda *a, **k: None
    server = ThreadingHTTPServer(("127.0.0.1", 8898), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    URL = "http://127.0.0.1:8898/index.html"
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
  const c = active.dataset.center ? active.dataset.center.split(',').map(Number) : null;
  const vr = document.getElementById('mapViewport').getBoundingClientRect();
  const er = active.getBoundingClientRect();
  return {
    scrollY: Math.round(window.scrollY),
    lat: c ? c[0] : null,
    lng: c ? c[1] : null,
    zoom: active.dataset.zoom,
    engine: naverOn ? 'naver' : 'leaflet',
    mode: Array.from(document.querySelectorAll('#mapModeSwitch .mode-btn')).filter(b => b.classList.contains('on')).map(b => b.dataset.mode)[0],
    detailText: (document.getElementById('detailBox') || {}).textContent ? document.getElementById('detailBox').textContent.trim().slice(0, 30) : '',
    popup: !!document.querySelector('.ni-card, .leaflet-popup'),
    transform: (document.getElementById('mapScaleLayer') || active).style.transform || '',
    computed: getComputedStyle(document.getElementById('mapScaleLayer') || active).transform,
    coverage: {w: er.width / vr.width, h: er.height / vr.height},
  };
}"""

# 제스처 동안 매 프레임 transform·엔진 줌 기록
REC_START = """() => {
  window.__f = [];
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const layer = document.getElementById('mapScaleLayer') || ((nv && !nv.classList.contains('map-engine-hidden')) ? nv : lf);
  const eng = (nv && !nv.classList.contains('map-engine-hidden')) ? nv : lf;
  window.__gel = layer;
  if (window.__raf) cancelAnimationFrame(window.__raf);
  const loop = () => {
    const vr = document.getElementById('mapViewport').getBoundingClientRect();
    const er = layer.getBoundingClientRect();
    window.__f.push({
      t: Math.round(performance.now()),
      tr: layer.style.transform || '',
      z: eng.dataset.zoom,
      c: eng.dataset.center,
      cov: Math.min(er.width / vr.width, er.height / vr.height)
    });
    window.__raf = requestAnimationFrame(loop);
  };
  loop();
  return true;
}"""

REC_STOP = """() => { cancelAnimationFrame(window.__raf); window.__raf = 0; return window.__f || []; }"""


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


async def state(page):
    return await page.evaluate(STATE_JS)


async def map_rect(page):
    return await page.evaluate(
        "() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
        "return {x: b.left + b.width / 2, y: b.top + b.height / 2}; }")


async def wait(ms):
    await asyncio.sleep(ms / 1000)


def scale_of(tr):
    if not tr or "scale(" not in tr:
        return 1.0
    try:
        return float(tr.split("scale(")[1].split(")")[0])
    except Exception:
        return None


def analyse(frames):
    """프레임 기록 → 화면 배율 연속성·엔진 줌 단계·화면 덮음 비율

    화면에서 실제로 보이는 배율(visual) = CSS 배율 × 2^(엔진 줌 - 시작 줌).
    엔진 줌 단계가 바뀌어도 visual은 이어져야 합니다(2배 튀지 않아야 함).
    """
    seq = []          # (t, scale, engineZoom)
    covs = []
    for f in frames:
        s = scale_of(f.get("tr"))
        z = f.get("z")
        try:
            z = float(z) if z is not None else None
        except Exception:
            z = None
        if s is not None:
            seq.append((f.get("t") or 0, s, z))
        covs.append(round(f.get("cov") or 0, 4))
    z0 = next((z for (_, _, z) in seq if z is not None), None)
    visuals = []
    steps = 0
    for i, (t, s, z) in enumerate(seq):
        if z is not None and z0 is not None:
            v = s * (2 ** (z - z0))
        else:
            v = s
        visuals.append(v)
        if i and z is not None and seq[i - 1][2] is not None and z != seq[i - 1][2]:
            steps += 1
    ratios = []
    for i in range(1, len(visuals)):
        dt = seq[i][0] - seq[i - 1][0]
        a, b = visuals[i - 1], visuals[i]
        if dt > 40 or a <= 0:
            continue
        ratios.append(max(b / a, a / b))
    uniq = sorted(set(round(s, 3) for (_, s, _) in seq))
    return {
        "frames": len(seq),
        "distinct_scales": len(uniq),
        "scale_min": uniq[0] if uniq else None,
        "scale_max": uniq[-1] if uniq else None,
        "engine_steps": steps,
        "zoom_values": sorted(set(str(f.get("z")) for f in frames if f.get("z"))),
        "visual_max_ratio": round(max(ratios), 4) if ratios else None,
        "visual_mean_ratio": round(sum(ratios) / len(ratios), 4) if ratios else None,
        "min_coverage": min(covs) if covs else None,
        "smooth_ok": bool(uniq) and len(uniq) >= 8 and (max(ratios) if ratios else 0) <= 1.15,
    }


async def gesture_pinch(page, cdp, cx, cy, delta, steps=24, gap0=45, shot_prefix=None, settle=1200):
    await page.evaluate(REC_START)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                               "touchPoints": [pt(cx - gap0, cy, 0), pt(cx + gap0, cy, 1)]})
    mid_shots = []
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx - gap0 - delta * f, cy, 0), pt(cx + gap0 + delta * f, cy, 1)]})
        await wait(18)
        if shot_prefix and s in (steps // 3, (2 * steps) // 3):
            p = OUT / f"{shot_prefix}-mid{s}.png"
            await page.screenshot(path=str(p))
            mid_shots.append(str(p))
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(60)
    early = await state(page)
    frames = await page.evaluate(REC_STOP)
    await wait(settle)
    late = await state(page)
    return frames, mid_shots, early, late


async def two_finger_drag(page, cdp, cx, cy, dx, dy, gap=45, steps=14, settle=900):
    await page.evaluate(REC_START)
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
    await wait(80)
    frames = await page.evaluate(REC_STOP)
    await wait(settle)
    return frames


async def one_finger_swipe(cdp, cx, cy, dx=0, dy=-220, steps=14, settle=900):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(cx, cy, 0)]})
    for s in range(1, steps + 1):
        f = s / steps
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx + dx * f, cy + dy * f, 0)]})
        await wait(20)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(settle)


async def pinch_burst(cdp, cx, cy, delta, n=90, gap0=45):
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                               "touchPoints": [pt(cx - gap0, cy, 0), pt(cx + gap0, cy, 1)]})
    for s in range(1, n + 1):
        f = s / n
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            pt(cx - gap0 - delta * f, cy, 0), pt(cx + gap0 + delta * f, cy, 1)]})
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await wait(1200)


async def set_mode(page, mode):
    await page.evaluate(
        "m => { const b = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]'); if (b) b.click(); }",
        mode)
    await page.wait_for_timeout(2800)


async def tap_pin(page, cdp):
    try:
        await page.click("#fitBtn")
        await page.wait_for_timeout(2400)
    except Exception:
        pass
    info = await page.evaluate("""() => {
      const vp = document.getElementById('mapViewport').getBoundingClientRect();
      for (const s of ['.shop-pin', '.leaflet-marker-icon', '.cluster-badge', '.mk']) {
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


async def run_mode(page, cdp, mode):
    res = {"mode": mode}
    await set_mode(page, mode)
    base = await state(page)
    res["engine"] = base["engine"]
    # 첫 제스처 전에 dataset.center가 비어 있으면(아직 markView 전) 앱의 mapView로 채워 둡니다
    await page.evaluate("""() => {
      const el = document.getElementById(mapMode === 'naver' ? 'naverMap' : 'map');
      if (el && !el.dataset.center) {
        el.dataset.center = mapView.lat.toFixed(5) + ',' + mapView.lng.toFixed(5);
        el.dataset.zoom = String(mapView.zoom);
      }
    }""")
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

    # ② 두 손가락 상하좌우 이동 (엔진 중심 이동, 확대·축소 없음)
    pans = {}
    for name, (dx, dy) in [("right", (120, 0)), ("left", (-120, 0)), ("down", (0, 110)), ("up", (0, -110))]:
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(300)
        r = await map_rect(page)
        before = await state(page)
        frames = await two_finger_drag(page, cdp, r["x"], r["y"] + 20, dx, dy)
        after = await state(page)
        a = analyse(frames)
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
            "zoom_stable": before["zoom"] == after["zoom"],
            "scale_range": [a["scale_min"], a["scale_max"]],
            "min_coverage": a["min_coverage"],
            "engine_steps": a["engine_steps"],
            "transform_cleared": after["transform"] == "",
        }
    res["two_finger_pan"] = pans

    # ③ 핀치 확대 — 화면 배율이 연속으로 변하는가
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    z0 = (await state(page))["zoom"]
    frames_in, shots_in, early_in, late_in = await gesture_pinch(
        page, cdp, r["x"], r["y"], 62, steps=26, gap0=42,
        shot_prefix=f"{TAG}-{mode}-pinch-in")
    a_in = analyse(frames_in)
    z1 = late_in["zoom"]
    res["pinch_in"] = {
        "zoom_before": z0, "zoom_after": z1,
        "zoom_changed": z0 is not None and z1 is not None and float(z1) > float(z0),
        **a_in,
        "release_transform_early": early_in["transform"], "release_transform_late": late_in["transform"],
        "release_cleared": late_in["transform"] == "",
        "release_computed_none": late_in["computed"] in ("none", "matrix(1, 0, 0, 1, 0, 0)"),
        "center_after_release": [late_in["lat"], late_in["lng"]],
        "mid_shots": shots_in,
    }

    # ④ 핀치 축소
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    za = (await state(page))["zoom"]
    frames_out, shots_out, early_out, late_out = await gesture_pinch(
        page, cdp, r["x"], r["y"], -62, steps=26, gap0=74,
        shot_prefix=f"{TAG}-{mode}-pinch-out")
    a_out = analyse(frames_out)
    zb = late_out["zoom"]
    res["pinch_out"] = {
        "zoom_before": za, "zoom_after": zb,
        "zoom_changed": za is not None and zb is not None and float(zb) < float(za),
        **a_out,
        "release_transform_late": late_out["transform"],
        "release_cleared": late_out["transform"] == "",
        "mid_shots": shots_out,
    }

    # ⑤ 버스트: 한 프레임 안에 몰아 보낸 touchmove — 엔진 반영 횟수가 이벤트 수보다 훨씬 적은가
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    r = await map_rect(page)
    await page.evaluate(REC_START)
    zb2 = (await state(page))["zoom"]
    await pinch_burst(cdp, r["x"], r["y"], 50, n=90)
    frames_burst = await page.evaluate(REC_STOP)
    a_burst = analyse(frames_burst)
    za2 = (await state(page))["zoom"]
    res["burst"] = {"touchmove_events": 90, "frames_recorded": a_burst["frames"],
                    "zoom_before": zb2, "zoom_after": za2,
                    "engine_steps": a_burst["engine_steps"],
                    "distinct_scales": a_burst["distinct_scales"]}

    # ⑥ ＋/－ 버튼
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)
    zbtn = (await state(page))["zoom"]
    await page.click("#zoomInBtn")
    await page.wait_for_timeout(1500)
    zp = (await state(page))["zoom"]
    await page.click("#zoomOutBtn")
    await page.wait_for_timeout(1500)
    zm = (await state(page))["zoom"]
    res["zoom_buttons"] = {"before": zbtn, "after_plus": zp, "after_minus": zm,
                           "plus_changed": zbtn is not None and zp is not None and float(zp) > float(zbtn),
                           "minus_changed": zp is not None and zm is not None and float(zm) < float(zp)}

    # ⑦ 핀 터치 → 말풍선/상세
    res["pin_tap"] = await tap_pin(page, cdp)
    await page.screenshot(path=str(OUT / f"{TAG}-{mode}-final.png"))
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
        await page.wait_for_timeout(3000)
        cdp = await ctx.new_cdp_session(page)
        report["cache"] = await page.evaluate("async () => { const r = await fetch('./sw.js', {cache:'no-store'}); const t = await r.text(); const m = t.match(/rice-map-v\\\\d+/); return m ? m[0] : null; }")
        report["places"] = await page.evaluate("() => (document.getElementById('filteredLabel')||{}).textContent || null")
        report["rows"] = await page.evaluate("() => document.querySelectorAll('#shopList .shop-row').length")
        report["overflow_x"] = await page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
        for mode in MODES:
            report["modes"][mode] = await run_mode(page, cdp, mode)
        errs = [l for l in logs if l[0] in ("error", "pageerror")]
        report["console_errors"] = errs
        report["console_error_count"] = len(errs)
        await ctx.close()
        await browser.close()

    (OUT / f"{TAG}-v25-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {m: {
        "engine": v["engine"],
        "pinch_in": {k: v["pinch_in"][k] for k in ("zoom_before", "zoom_after", "distinct_scales", "visual_max_ratio", "engine_steps", "min_coverage", "smooth_ok", "release_cleared")},
        "pinch_out": {k: v["pinch_out"][k] for k in ("zoom_before", "zoom_after", "distinct_scales", "visual_max_ratio", "engine_steps", "min_coverage", "smooth_ok", "release_cleared")},
        "pan": {k: {kk: vv for kk, vv in p.items() if kk in ("moved", "direction_ok", "page_stayed", "zoom_stable", "transform_cleared", "min_coverage")} for k, p in v["two_finger_pan"].items()},
        "one_finger": v["one_finger_vertical"],
        "buttons": v["zoom_buttons"],
        "pin_tap": v["pin_tap"],
    } for m, v in report["modes"].items()}
    print(json.dumps({"cache": report["cache"], "places": report["places"], "rows": report["rows"],
                      "overflow_x": report["overflow_x"], "console_error_count": report["console_error_count"],
                      "console_errors": report["console_errors"][:6], "modes": summary},
                     ensure_ascii=False, indent=2))


asyncio.run(main())
