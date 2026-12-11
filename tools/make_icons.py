#!/usr/bin/env python3
"""쌀디저트 지도 앱 아이콘 생성 — shots/icons/option-3-edited-v4.png → PWA 아이콘 5종.

화연님이 승인한 v4 시안(1254×1254)에서
  icon-192.png / icon-512.png / icon-512-maskable.png / apple-touch-icon.png / favicon.png
를 다시 만든다.

- any(192·512)·favicon: 시안 전체를 LANCZOS로 줄이고 기존 아이콘과 같은 18.75% 둥근 모서리.
- maskable: 안드로이드 마스킹(원·스퀘어)에서 잘리지 않도록 배경(크림)을 넓게 깔고
  그림 내용을 아이콘 높이의 76%(가장자리 여백 약 12%)로 줄여 가운데에 놓는다.
  (maskable 안전 영역 = 가운데 지름 80% 원 안)
- apple-touch-icon: iOS가 모서리를 깎으므로 투명 없이 꽉 찬 정사각 크림.

사용: python3 tools/make_icons.py   (work/rice-map 에서 실행)
"""
from PIL import Image, ImageDraw
import numpy as np

SRC = "shots/icons/option-3-edited-v4.png"
CREAM = (249, 241, 233)      # 시안 배경 크림
ROUND_RATIO = 0.1875         # 기존 icon-512.png 모서리 반경(96/512)
MASKABLE_CONTENT = 0.76      # 아이콘 높이 대비 내용 높이


def rnd(im: Image.Image, ratio: float) -> Image.Image:
    """둥근 모서리 알파 마스크 (4배 슈퍼샘플)."""
    w, h = im.size
    r = ratio * w
    s = 4
    m = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=r * s, fill=255)
    m = m.resize((w, h), Image.LANCZOS)
    out = im.convert("RGBA")
    out.putalpha(m)
    return out


def content_box(im: Image.Image, bg, thr=18):
    a = np.array(im.convert("RGB")).astype(int)
    d = np.abs(a - np.array(bg)).sum(2)
    ys, xs = np.nonzero(d > thr)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def main():
    src = Image.open(SRC).convert("RGB")

    # 배경색: 테두리 20px 링의 중앙값
    a = np.array(src)
    ring = np.concatenate([a[:20].reshape(-1, 3), a[-20:].reshape(-1, 3),
                           a[:, :20].reshape(-1, 3), a[:, -20:].reshape(-1, 3)])
    bg = tuple(int(v) for v in np.median(ring, 0))
    print("배경색", bg)

    # 1) any 아이콘 — 시안 전체
    for size, name in ((512, "icon-512.png"), (192, "icon-192.png")):
        im = src.resize((size, size), Image.LANCZOS)
        rnd(im, ROUND_RATIO).save(name, optimize=True)
        print(name, size)

    # 2) favicon 64 — 시안 전체, 둥근 모서리
    im = src.resize((64, 64), Image.LANCZOS)
    rnd(im, ROUND_RATIO).save("favicon.png", optimize=True)
    print("favicon.png", 64)

    # 3) apple-touch-icon 180 — 투명 없는 정사각
    src.resize((180, 180), Image.LANCZOS).save("apple-touch-icon.png", optimize=True)
    print("apple-touch-icon.png", 180)

    # 4) maskable 512 — 내용을 안전 영역 안으로
    #    내용 상자에 여백(60px)을 더해 잘라 내고, 배경과 이어지도록 가장자리를 부드럽게 섞는다.
    x0, y0, x1, y1 = content_box(src, bg)
    ch = y1 - y0
    print("내용 영역", (x0, y0, x1, y1), "크기", (x1 - x0, ch))
    pad = 60
    bx0, by0 = max(0, x0 - pad), max(0, y0 - pad)
    bx1, by1 = min(src.width, x1 + pad), min(src.height, y1 + pad)
    target_h = MASKABLE_CONTENT * 512
    scale = target_h / ch
    crop = src.crop((bx0, by0, bx1, by1))
    crop = crop.resize((round(crop.width * scale), round(crop.height * scale)), Image.LANCZOS)

    # 가장자리 페더(약 18px) — 시안의 옅은 배경 그라데이션이 사각 테두리로 보이지 않게
    feather = 18
    m = Image.new("L", crop.size, 255)
    d = ImageDraw.Draw(m)
    w, h = crop.size
    for i in range(feather):
        v = round(255 * i / feather)
        d.rectangle([i, i, w - 1 - i, h - 1 - i], outline=v)
    canvas = Image.new("RGB", (512, 512), bg)
    canvas.paste(crop, ((512 - crop.width) // 2, (512 - crop.height) // 2), m)
    canvas.save("icon-512-maskable.png", optimize=True)
    print("icon-512-maskable.png 512, 붙인 그림", crop.size,
          "내용 위아래 여백", (512 - round(ch * scale)) // 2, "px")

    # 5) 확인용 미리보기 — maskable 원/스퀘어 마스킹
    mask = Image.open("icon-512-maskable.png").convert("RGB")
    m = Image.new("L", (512 * 4, 512 * 4), 0)
    d = ImageDraw.Draw(m)
    d.ellipse([0, 0, 512 * 4 - 1, 512 * 4 - 1], fill=255)
    circle = mask.copy()
    circle.putalpha(m.resize((512, 512), Image.LANCZOS))
    squircle = rnd(mask, 0.22)

    sheet = Image.new("RGB", (512 * 3 + 40 * 4, 512 + 80), (255, 255, 255))
    x = 40
    for img in (mask, circle, squircle):
        if img.mode == "RGBA":
            base = Image.new("RGB", img.size, (255, 255, 255))
            base.paste(img, (0, 0), img)
            img = base
        sheet.paste(img, (x, 40))
        x += 512 + 40
    sheet.save("shots/icons/preview-maskable-20261211.png")
    print("shots/icons/preview-maskable-20261211.png")


if __name__ == "__main__":
    main()
