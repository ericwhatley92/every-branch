"""Deterministic synthetic demonstration images (ADR-0004).

Nothing here depicts a real person. Portraits are silhouettes, documents are typeset, and every
image is marked "FICTIONAL DEMO". Output is cached so repeated seeding (tests) stays fast.
"""

import io
import random
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SEPIA_DARK, SEPIA_MID, SEPIA_LIGHT = (74, 52, 34), (150, 116, 82), (226, 204, 168)
PAPER, INK = (242, 234, 214), (52, 44, 38)


def _font(size: int):
    return ImageFont.load_default(size=size)


def _watermark(img: Image.Image) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    font = _font(max(18, img.width // 22))
    text = "FICTIONAL DEMO"
    w = draw.textlength(text, font=font)
    draw.text(
        ((img.width - w) / 2, img.height - font.size * 2),
        text,
        font=font,
        fill=(255, 255, 255, 150),
    )
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"))


def _png(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


def _sepia_background(w, h, rnd) -> Image.Image:
    img = Image.new("RGB", (w, h), SEPIA_MID)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        c = tuple(int(SEPIA_LIGHT[i] * (1 - t) + SEPIA_MID[i] * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=c)
    noise = Image.effect_noise((w, h), 18).convert("RGB")
    return Image.blend(img, noise, 0.08)


def _silhouette(draw, cx, base_y, scale, shade):
    head_r = 34 * scale
    draw.ellipse(
        [cx - head_r, base_y - 260 * scale, cx + head_r, base_y - 260 * scale + 2 * head_r],
        fill=shade,
    )
    draw.ellipse(
        [cx - 95 * scale, base_y - 175 * scale, cx + 95 * scale, base_y + 40 * scale], fill=shade
    )


@lru_cache(maxsize=64)
def portrait(caption: str, seed: int = 1) -> bytes:
    rnd = random.Random(seed)
    w, h = 600, 760
    img = _sepia_background(w, h, rnd)
    draw = ImageDraw.Draw(img)
    _silhouette(draw, w / 2, h * 0.82, 1.6, SEPIA_DARK)
    vignette = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vignette).ellipse([40, 30, w - 40, h - 30], fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(60))
    img = Image.composite(img, Image.new("RGB", (w, h), (40, 28, 18)), vignette)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, h - 70, w, h], fill=(36, 26, 18))
    font = _font(26)
    tw = draw.textlength(caption, font=font)
    draw.text(((w - tw) / 2, h - 55), caption, font=font, fill=SEPIA_LIGHT)
    _watermark(img)
    return _png(img)


@lru_cache(maxsize=64)
def group_photo(caption: str, people: int, seed: int = 1) -> bytes:
    rnd = random.Random(seed)
    w, h = 900, 620
    img = _sepia_background(w, h, rnd)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, h * 0.62, w, h], fill=(120, 92, 64))  # ground / porch
    for i in range(people):
        cx = w * (i + 1) / (people + 1) + rnd.randint(-15, 15)
        back = i % 2 == 0 and people > 3
        scale = rnd.uniform(0.75, 1.0) * (0.85 if back else 1.0)
        base = h * (0.70 if back else 0.80)
        shade = tuple(max(0, c - rnd.randint(0, 25)) for c in SEPIA_DARK)
        _silhouette(draw, cx, base, scale, shade)
    draw.rectangle([0, h - 60, w, h], fill=(36, 26, 18))
    font = _font(24)
    tw = draw.textlength(caption, font=font)
    draw.text(((w - tw) / 2, h - 47), caption, font=font, fill=SEPIA_LIGHT)
    _watermark(img)
    return _png(img)


@lru_cache(maxsize=64)
def document(title: str, lines: tuple[str, ...], seed: int = 1) -> bytes:
    w, h = 850, 1100
    img = Image.new("RGB", (w, h), PAPER)
    noise = Image.effect_noise((w, h), 10).convert("RGB")
    img = Image.blend(img, noise, 0.05)
    draw = ImageDraw.Draw(img)
    draw.rectangle([30, 30, w - 30, h - 30], outline=(160, 140, 110), width=3)
    draw.text((70, 70), title, font=_font(34), fill=INK)
    draw.line([(70, 125), (w - 70, 125)], fill=(120, 100, 80), width=2)
    y = 160
    for line in lines:
        draw.text((70, y), line, font=_font(24), fill=INK)
        y += 40
    draw.text((w - 330, h - 120), "FICTIONAL RECORD", font=_font(28), fill=(150, 40, 30))
    draw.rectangle([w - 345, h - 130, w - 70, h - 80], outline=(150, 40, 30), width=3)
    _watermark(img)
    return _png(img)


@lru_cache(maxsize=64)
def recipe_card(title: str, lines: tuple[str, ...], hand: str, seed: int = 1) -> bytes:
    rnd = random.Random(seed)
    w, h = 900, 560
    img = Image.new("RGB", (w, h), (250, 246, 232))
    draw = ImageDraw.Draw(img)
    draw.line([(0, 90), (w, 90)], fill=(205, 70, 70), width=3)
    for y in range(130, h, 42):
        draw.line([(0, y), (w, y)], fill=(160, 190, 220), width=2)
    ink = (38, 52, 120)
    draw.text((40, 30), title, font=_font(38), fill=ink)
    draw.text((w - 300, 40), f"from {hand}", font=_font(22), fill=ink)
    y = 100
    for line in lines:
        draw.text((50 + rnd.randint(-4, 4), y + rnd.randint(0, 4)), line, font=_font(26), fill=ink)
        y += 42
    stain = Image.new("L", (w, h), 0)
    sx, sy = rnd.randint(500, 800), rnd.randint(300, 480)
    ImageDraw.Draw(stain).ellipse([sx, sy, sx + 90, sy + 70], fill=40)
    stain = stain.filter(ImageFilter.GaussianBlur(12))
    img = Image.composite(Image.new("RGB", (w, h), (205, 170, 120)), img, stain)
    _watermark(img)
    return _png(img)
