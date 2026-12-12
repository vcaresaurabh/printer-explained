#!/usr/bin/env python3
"""Draw the favicons and the social-share image from the logo.

    python3 tools/make_brand_assets.py

Run this only if the logo or brand colors change. The results are saved in
src/static/ and committed, so the normal build does not need it.
Needs Pillow, fontTools and brotli (pip install pillow fonttools brotli).
"""

import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = SRC / "static"
OUT.mkdir(parents=True, exist_ok=True)

PLUM, BLUSH, CREAM, INK = "#5A2D52", "#F1C6B5", "#F6F1E7", "#221D18"

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">'
       '<path d="M7 3h18l10 10v20H20l-8 6v-6H7z" fill="{page}"/><path d="M25 3v10h10z" fill="{fold}"/>'
       '<path d="M12 17h15M12 23h10" stroke="{lines}" stroke-width="2.6" stroke-linecap="round"/></svg>\n')


def mark(size, page=PLUM, fold=BLUSH, lines=CREAM, scale=4):
    """The logo mark drawn at `size` pixels, with smooth edges."""
    s = size * scale
    k = s / 40.0
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(x * k, y * k) for x, y in [(7, 3), (25, 3), (35, 13), (35, 33), (20, 33), (12, 39), (12, 33), (7, 33)]], fill=page)
    d.polygon([(x * k, y * k) for x, y in [(25, 3), (25, 13), (35, 13)]], fill=fold)
    w = 2.6 * k
    for (x0, y0, x1, y1) in [(12, 17, 27, 17), (12, 23, 22, 23)]:
        d.line([(x0 * k, y0 * k), (x1 * k, y1 * k)], fill=lines, width=round(w))
        for (cx, cy) in [(x0, y0), (x1, y1)]:
            d.ellipse([cx * k - w / 2, cy * k - w / 2, cx * k + w / 2, cy * k + w / 2], fill=lines)
    return im.resize((size, size), Image.LANCZOS)


def static_font(woff2, axes, tmp):
    font = TTFont(str(woff2))
    if "fvar" in font:
        font = instantiateVariableFont(font, axes)
    font.flavor = None
    path = Path(tmp) / (woff2.stem + "-" + "-".join("%s%d" % kv for kv in axes.items()) + ".ttf")
    font.save(str(path))
    return str(path)


def main():
    (OUT / "favicon.svg").write_text(SVG.format(page=PLUM, fold=BLUSH, lines=CREAM), encoding="utf-8")

    mark(48).save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])

    touch = Image.new("RGB", (180, 180), CREAM)
    m = mark(124)
    touch.paste(m, (28, 28), m)
    touch.save(OUT / "apple-touch-icon.png", optimize=True)

    # Social-share image, 1200 x 630.
    with tempfile.TemporaryDirectory() as tmp:
        serif = static_font(SRC / "fonts" / "fraunces-roman.woff2", {"wght": 600, "opsz": 144}, tmp)
        serif_it = static_font(SRC / "fonts" / "fraunces-italic.woff2", {"wght": 500, "opsz": 144}, tmp)
        sans = static_font(SRC / "fonts" / "atkinson-700.woff2", {}, tmp)

        photo = Image.open(SRC / "img" / "hero.jpg").convert("RGB")
        w, h = photo.size
        target = 1200 / 630
        crop_h = round(w / target)
        top = max(0, (h - crop_h) // 2)
        og = photo.crop((0, top, w, top + crop_h)).resize((1200, 630), Image.LANCZOS).convert("RGBA")

        shade = Image.new("RGBA", (1200, 630), (0, 0, 0, 0))
        px = shade.load()
        for x in range(1200):
            t = x / 1199
            alpha = 0.95 if t < 0.42 else 0.95 - (t - 0.42) / 0.58 * 0.6
            a = round(255 * alpha)
            for y in range(630):
                px[x, y] = (30, 23, 25, a)
        og = Image.alpha_composite(og, shade)

        d = ImageDraw.Draw(og)
        m = mark(84, page=BLUSH, fold=CREAM, lines=PLUM)
        og.paste(m, (80, 86), m)
        f_brand = ImageFont.truetype(serif, 52)
        f_brand_it = ImageFont.truetype(serif_it, 52)
        d.text((184, 98), "Print Assist", font=f_brand, fill=CREAM)
        d.text((184 + d.textlength("Print Assist ", font=f_brand), 98), "Guide", font=f_brand_it, fill=BLUSH)
        f_big = ImageFont.truetype(serif, 86)
        f_big_it = ImageFont.truetype(serif_it, 86)
        d.text((80, 250), "Printer trouble,", font=f_big, fill=CREAM)
        d.text((80, 344), "explained in", font=f_big, fill=CREAM)
        d.text((80 + d.textlength("explained in ", font=f_big), 344), "plain English.", font=f_big_it, fill=BLUSH)
        f_small = ImageFont.truetype(sans, 30)
        d.text((80, 500), "Free, independent written guides", font=f_small, fill="#E9DCCB")
        og.convert("RGB").save(OUT / "og.jpg", "JPEG", quality=84, optimize=True, progressive=True)

    for f in sorted(OUT.iterdir()):
        print("%-24s %6.1f KB" % (f.name, f.stat().st_size / 1024))


if __name__ == "__main__":
    main()
