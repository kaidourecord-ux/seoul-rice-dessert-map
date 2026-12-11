#!/usr/bin/env python3
"""네이버 말풍선(.ni-card)이 열린 상태가 ‘지도 이동’을 막는지 확인 (DOM 위치·터치 통과 여부)"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")


def pt(x, y, i):
    return {"x": x, "y": y, "id": i, "radiusX": 8, "radiusY": 8, "force": 1}


ENG = """() => {
  const nv = document.getElementById('naverMap');
  const nvOn = nv && !nv.classList.contains('map-engine-hidden');
  let lat = null, lng = null, zoom = null;
  try {
    if (nvOn && naverMap) { const c = naverMap.getCenter(); lat = c.lat(); lng = c.lng(); zoom = naverMap.getZoom(); }
    else if (map) { const c = map.getCenter(); lat = c.lat; lng = c.lng; zoom = map.getZoom(); }
  } catch (e) {}
  const card = document.querySelector('.ni-card');
  const cr = card ? card.getBoundingClientRect() : null;
  return {engine: nvOn ? 'naver' : 'leaflet', lat, lng, zoom, scrollY: Math.round(window.scrollY),
          moveOn: document.getElementById('moveBtn').classList.contains('on'),
          card: cr ? {l: cr.left, t: cr.top, w: cr.width, h: cr.height, cx: cr.left + cr.width / 2, cy: cr.top + cr.height / 2} : null,
          va: document.getElementById('mapViewport').getBoundingClientRect().toJSON()};
}"""


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
        p = await ctx.new_page()
        await p.goto(URL, wait_until="domcontentloaded")
        for _ in range(70):
            if await p.evaluate("() => !document.getElementById('splash')"):
                break
            await p.wait_for_timeout(200)
        await p.wait_for_timeout(3500)
        await p.evaluate("() => { const v = document.getElementById('mapViewport'); v.scrollIntoView({block:'center'}); }")
        await p.wait_for_timeout(600)
        cdp = await ctx.new_cdp_session(p)

        # 지도 가운데로 가게 하나 선택해 말풍선 열기
        await p.evaluate("""() => {
          const list = allPlaces().filter(s => s.lat && s.lng);
          const s = list[Math.floor(list.length / 2)];
          naverMap.setCenter(new naver.maps.LatLng(s.lat, s.lng));
          naverMap.setZoom(13);
          setTimeout(() => { try { openNaverPopup(s.id); } catch (e) { window.__err = String(e); } }, 600);
        }""")
        await p.wait_for_timeout(2200)
        dom = await p.evaluate("""() => {
          const card = document.querySelector('.ni-card');
          if (!card) return {card: false, err: window.__err || null};
          const chain = [];
          let n = card;
          for (let i = 0; i < 8 && n; i++) {
            chain.push(n.tagName + (n.id ? '#' + n.id : '') + (typeof n.className === 'string' && n.className ? '.' + n.className.split(' ').join('.') : ''));
            n = n.parentElement;
          }
          const r = card.getBoundingClientRect();
          const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return {card: true, chain, insideNaver: document.getElementById('naverMap').contains(card),
                  ta: card ? getComputedStyle(card).touchAction : null,
                  hit: hit ? hit.tagName + '.' + (typeof hit.className === 'string' ? hit.className : '') : null,
                  rect: {l: Math.round(r.left), t: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)}};
        }""")
        print("ni-card:", json.dumps(dom, ensure_ascii=False, indent=1))

        s0 = await p.evaluate(ENG)
        print("state:", json.dumps({k: s0[k] for k in ("lat", "lng", "zoom", "scrollY", "moveOn")}, ensure_ascii=False))
        await p.evaluate("() => document.getElementById('moveBtn').click()")
        await p.wait_for_timeout(500)
        s1 = await p.evaluate(ENG)
        # 말풍선 위에서 위로 밀기
        tx, ty = (s1["card"]["cx"], s1["card"]["cy"]) if s1["card"] else (195, 400)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(tx, ty, 0)]})
        for i in range(1, 15):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(tx, ty - 10 * i, 0)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await p.wait_for_timeout(1200)
        s2 = await p.evaluate(ENG)
        print("after drag on card:", json.dumps({k: s2[k] for k in ("lat", "lng", "zoom", "scrollY")}, ensure_ascii=False))

        # 말풍선을 닫은 뒤 같은 지점에서 밀기
        await p.evaluate("() => { try { closeMapPopups(); } catch (e) { try { naverInfo.close(); } catch (e2) {} } }")
        await p.wait_for_timeout(400)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(tx, ty, 0)]})
        for i in range(1, 15):
            await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(tx, ty - 10 * i, 0)]})
            await asyncio.sleep(0.02)
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        await p.wait_for_timeout(1200)
        s3 = await p.evaluate(ENG)
        print("after drag closed:", json.dumps({k: s3[k] for k in ("lat", "lng", "zoom", "scrollY")}, ensure_ascii=False))
        await p.screenshot(path="shots/v26-live/diag-nicard.png")
        await b.close()


asyncio.run(main())
