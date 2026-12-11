#!/usr/bin/env python3
"""쌀디저트 지도 — 한 손가락 스크롤 · 두 손가락 이동/확대 검증

확인 항목
- 3개 지도 모드(네이버·구글·기본) 모두에서
  ① 한 손가락 세로 스와이프 → 페이지가 스크롤되고 지도 중심은 그대로
  ② 두 손가락 핀치 → 확대/축소(줌 변화)
  ③ 두 손가락 드래그 → 지도 중심 이동
  ④ ＋/－ 버튼 → 줌 변화
  ⑤ 핀(가게) 터치 → 말풍선/상세 카드
  ⑥ 콘솔 오류 0건
- 지도 요소의 touch-action 값, 안내 문구·aria-label

사용 예:
  LD_LIBRARY_PATH=/workspace/tmp/root/usr/lib/x86_64-linux-gnu:/workspace/tmp/root/lib/x86_64-linux-gnu \
    python3 tools/verify_touch_modes.py https://kaidourecord-ux.github.io/seoul-rice-dessert-map/ shots/touch-live live
"""
import asyncio
import json
import sys
from pathlib import Path
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899/index.html"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots/touch-local")
TAG = sys.argv[3] if len(sys.argv) > 3 else "local"
OUT.mkdir(parents=True, exist_ok=True)

PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

STATE_JS = """() => {
  const nv = document.getElementById('naverMap');
  const lf = document.getElementById('map');
  const active = (nv && !nv.classList.contains('map-engine-hidden')) ? nv : lf;
  return {
    scrollY: Math.round(window.scrollY),
    naver: nv ? {hidden: nv.classList.contains('map-engine-hidden'), center: nv.dataset.center || null, zoom: nv.dataset.zoom || null} : null,
    leaflet: lf ? {hidden: lf.classList.contains('map-engine-hidden'), center: lf.dataset.center || null, zoom: lf.dataset.zoom || null} : null,
    activeTouchAction: active ? getComputedStyle(active).touchAction : null,
    hint: (document.getElementById('mapHint') || {}).textContent || null,
    ariaMap: document.getElementById('map').getAttribute('aria-label'),
    ariaNaver: document.getElementById('naverMap').getAttribute('aria-label'),
    detailId: (document.getElementById('detailBox') || {}).dataset ? (document.getElementById('detailBox').dataset.id || null) : null,
    mode: Array.from(document.querySelectorAll('#mapModeSwitch .mode-btn')).filter(b => b.classList.contains('on')).map(b => b.dataset.mode)[0],
    scrollable: document.documentElement.scrollHeight - window.innerHeight,
  };
}"""


def view_of(st):
    """현재 보이는 엔진의 중심·줌"""
    key = "naver" if st["naver"] and not st["naver"]["hidden"] else "leaflet"
    v = st[key] or {}
    return key, v.get("center"), v.get("zoom")


async def gesture(cdp, points, steps=12, dy=0.0, spread=0.0):
    """두 손가락/한 손가락 제스처. points: 시작 좌표 목록, dy: 세로 이동, spread: 두번째 손가락 벌림"""
    def pts(off, sp):
        out = []
        for i, (x, y) in enumerate(points):
            yy = y + off
            if sp and i == 1:
                yy -= sp
            out.append({"x": x, "y": yy, "id": i, "radiusX": 8, "radiusY": 8, "force": 1})
        return out

    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": pts(0, 0)})
    for s in range(1, steps + 1):
        await cdp.send("Input.dispatchTouchEvent",
                       {"type": "touchMove", "touchPoints": pts(dy * s / steps, spread * s / steps)})
        await asyncio.sleep(0.03)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await asyncio.sleep(0.9)


async def map_point(page):
    return await page.evaluate(
        "() => { const b = document.getElementById('mapViewport').getBoundingClientRect();"
        "return {x: b.left + b.width / 2, y: b.top + b.height / 2, top: b.top, h: b.height}; }")


async def set_mode(page, mode):
    await page.evaluate("m => { const b = document.querySelector('#mapModeSwitch .mode-btn[data-mode=\"' + m + '\"]'); if (b) b.click(); }", mode)
    await page.wait_for_timeout(2500)


async def run_mode(page, cdp, mode, shots):
    res = {"mode": mode}
    before = await page.evaluate(STATE_JS)
    key, center0, zoom0 = view_of(before)
    res["engine"] = key
    res["touch_action"] = before["activeTouchAction"]
    res["center_before"] = center0
    res["zoom_before"] = zoom0
    res["scrollY_before"] = before["scrollY"]
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(300)

    p = await map_point(page)
    # ① 한 손가락 세로 스와이프 (위로 220px = 아래로 스크롤)
    await gesture(cdp, [(p["x"], p["y"] + 60)], steps=14, dy=-220)
    s1 = await page.evaluate(STATE_JS)
    _, c1, z1 = view_of(s1)
    res["one_finger"] = {
        "scrollY_after": s1["scrollY"],
        "page_scrolled": s1["scrollY"] > 40,
        "center_after": c1,
        "center_moved": bool(c1 and center0 and c1 != center0),
        "zoom_after": z1,
    }
    await page.screenshot(path=str(OUT / f"{TAG}-{mode}-1-after-one-finger.png"))

    # 한 손가락 가로 스와이프도 지도를 움직이지 않아야 함
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(200)
    p = await map_point(page)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
        {"x": p["x"] + 80, "y": p["y"], "id": 0, "radiusX": 8, "radiusY": 8, "force": 1}]})
    for s in range(1, 13):
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            {"x": p["x"] + 80 - 160 * s / 12, "y": p["y"], "id": 0, "radiusX": 8, "radiusY": 8, "force": 1}]})
        await asyncio.sleep(0.03)
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page.wait_for_timeout(900)
    s2 = await page.evaluate(STATE_JS)
    _, c2, z2 = view_of(s2)
    res["one_finger_horizontal"] = {"center_after": c2, "center_moved": bool(c2 and c1 and c2 != c1)}

    # ② 두 손가락 핀치 (벌려서 확대)
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(200)
    p = await map_point(page)
    await gesture(cdp, [(p["x"] - 35, p["y"]), (p["x"] + 35, p["y"])], steps=14, spread=85)
    s3 = await page.evaluate(STATE_JS)
    _, c3, z3 = view_of(s3)
    res["pinch"] = {"zoom_before": z2, "zoom_after": z3,
                    "zoom_changed": bool(z2 and z3 and float(z3) > float(z2))}
    await page.screenshot(path=str(OUT / f"{TAG}-{mode}-2-after-pinch.png"))

    # ③ 두 손가락 드래그 (같은 방향 세로 이동 = 지도 이동)
    p = await map_point(page)
    await gesture(cdp, [(p["x"] - 35, p["y"] + 50), (p["x"] + 35, p["y"] + 50)], steps=14, dy=-120)
    s4 = await page.evaluate(STATE_JS)
    _, c4, z4 = view_of(s4)
    res["two_finger_drag"] = {"center_before": c3, "center_after": c4,
                              "center_moved": bool(c4 and c3 and c4 != c3)}

    # ④ ＋ / － 버튼
    await page.click("#zoomInBtn")
    await page.wait_for_timeout(1200)
    s5 = await page.evaluate(STATE_JS)
    _, c5, z5 = view_of(s5)
    await page.click("#zoomOutBtn")
    await page.wait_for_timeout(1200)
    s6 = await page.evaluate(STATE_JS)
    _, c6, z6 = view_of(s6)
    res["zoom_buttons"] = {"before": z4, "after_plus": z5, "after_minus": z6,
                           "plus_changed": bool(z4 and z5 and float(z5) != float(z4)),
                           "minus_changed": bool(z5 and z6 and float(z6) != float(z5))}

    # ⑤ 핀 터치 → 말풍선/상세
    res["pin_tap"] = await tap_pin(page, cdp)
    return res


async def tap_pin(page, cdp):
    """지도 위 핀 하나를 찾아 두드리고, 말풍선 또는 상세 카드가 열리는지 확인"""
    info = await page.evaluate("""() => {
      const sel = ['.shop-pin', '.cluster-badge', '.leaflet-marker-icon', '.leaflet-marker-glass'];
      for (const s of sel) {
        const els = Array.from(document.querySelectorAll(s)).filter(e => {
          const r = e.getBoundingClientRect();
          const vp = document.getElementById('mapViewport').getBoundingClientRect();
          return r.width > 0 && r.height > 0 && r.top > vp.top + 4 && r.bottom < vp.bottom - 4 && r.left > vp.left && r.right < vp.right - 4;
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
    # 확대해서 단일 핀이 보이도록 (클러스터면 눌러서 펼침)
    await page.evaluate("window.scrollTo(0, %d)" % max(0, int(0)))
    await page.wait_for_timeout(200)
    x, y = info["x"], info["y"]
    for _ in range(2):
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
            {"x": x, "y": y, "id": 0, "radiusX": 6, "radiusY": 6, "force": 1}]})
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await page.wait_for_timeout(1400)
        state = await page.evaluate("""() => {
          const popup = document.querySelector('.leaflet-popup, .ni-card, #naverMap [class*="info"]');
          const detail = document.getElementById('detailBox');
          return {popup: !!popup, detailText: (detail ? detail.textContent.trim().slice(0, 40) : '')};
        }""")
        if state["popup"] or state["detailText"]:
            return {"found": True, "kind": info["kind"], "x": round(x), "y": round(y), **state}
        # 클러스터였으면 확대됐을 수 있으니 다시 핀 위치를 찾음
        again = await page.evaluate("""() => {
          for (const s of ['.shop-pin', '.leaflet-marker-icon']) {
            const els = Array.from(document.querySelectorAll(s)).filter(e => {
              const r = e.getBoundingClientRect();
              const vp = document.getElementById('mapViewport').getBoundingClientRect();
              return r.width > 0 && r.height > 0 && r.top > vp.top + 4 && r.bottom < vp.bottom - 4 && r.left > vp.left && r.right < vp.right - 4;
            });
            if (els.length) { const r = els[Math.floor(els.length / 2)].getBoundingClientRect();
              return {x: r.left + r.width / 2, y: r.top + r.height / 2}; }
          }
          return null;
        }""")
        if not again:
            break
        x, y = again["x"], again["y"]
    return {"found": True, "kind": info["kind"], "popup": False, "detailText": ""}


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
        # 스플래시가 닫힐 때까지
        for _ in range(60):
            gone = await page.evaluate("() => !document.getElementById('splash') && !document.documentElement.classList.contains('splash-lock')")
            if gone:
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(2500)
        cdp = await ctx.new_cdp_session(page)

        base = await page.evaluate(STATE_JS)
        report["hint"] = base["hint"]
        report["aria"] = {"map": base["ariaMap"], "naver": base["ariaNaver"]}
        report["overflow_x"] = await page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")

        for mode in ["naver", "google", "osm"]:
            await set_mode(page, mode)
            state = await page.evaluate(STATE_JS)
            report["modes"][mode] = await run_mode(page, cdp, mode, OUT)
            report["modes"][mode]["active_mode"] = state["mode"]
            await page.screenshot(path=str(OUT / f"{TAG}-{mode}-0-map.png"))

        errs = [l for l in logs if l[0] in ("error", "pageerror")]
        warns = [l for l in logs if l[0] == "warning"]
        report["console_errors"] = errs
        report["console_warnings"] = warns
        report["console_error_count"] = len(errs)
        await ctx.close()
        await browser.close()

    (OUT / f"{TAG}-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


asyncio.run(main())
