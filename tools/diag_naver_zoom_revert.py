#!/usr/bin/env python3
"""setZoom 직후 setCenter 연타 — 네이버 줌이 되돌아가는지 확인"""
import asyncio

from playwright.async_api import async_playwright

URL = "https://kaidourecord-ux.github.io/seoul-rice-dessert-map/"
PHONE = {"width": 390, "height": 844}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

RUN = """async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  naverMap.setZoom(6);
  naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969));
  await sleep(400);
  const samples = [];
  const snap = (tag) => samples.push([tag, naverMap.getZoom(), naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)]);
  snap('base');
  naverMap.setZoom(7);
  snap('after setZoom(7)');
  for (let i = 0; i < 20; i++) {
    naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969));
    await sleep(20);
  }
  snap('after 20 setCenter');
  await sleep(100); snap('+100');
  await sleep(400); snap('+500');
  await sleep(800); snap('+1.3s');
  return samples;
}"""

RUN2 = """async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  naverMap.setZoom(6);
  naverMap.setCenter(new naver.maps.LatLng(35.6905, 127.7969));
  await sleep(400);
  const samples = [];
  const snap = (tag) => samples.push([tag, naverMap.getZoom(), naverMap.getCenter().lat().toFixed(4), naverMap.getCenter().lng().toFixed(4)]);
  snap('base');
  // setZoom 없이 중심만 움직이는 연타 (순수 setCenter)
  for (let i = 0; i < 20; i++) {
    naverMap.setCenter(new naver.maps.LatLng(35.6905 + i * 0.001, 127.7969));
    await sleep(20);
  }
  snap('after 20 setCenter (no zoom change)');
  await sleep(500); snap('+500');
  return samples;
}"""


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True,
                                        has_touch=True, user_agent=UA)
        page = await ctx.new_page()
        page.on("pageerror", lambda e: print("PAGEERROR", str(e)[:200]))
        await page.goto(URL, wait_until="domcontentloaded")
        for _ in range(80):
            if await page.evaluate("() => !document.getElementById('splash')"):
                break
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(4000)
        print("RUN1 (setZoom + setCenter 연타):")
        for row in await page.evaluate(RUN):
            print("  ", row)
        print("RUN2 (setCenter만 연타):")
        for row in await page.evaluate(RUN2):
            print("  ", row)
        await ctx.close()
        await browser.close()


asyncio.run(main())
