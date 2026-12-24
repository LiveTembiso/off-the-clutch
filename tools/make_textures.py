#!/usr/bin/env python3
"""Draw the tiling world textures used by the street builder.

    python3 tools/make_textures.py

Writes PNGs into source_assets/textures/ (the street model carries its own copies). Sizes follow docs/asset_pipeline.md:
asphalt covers 4 m per tile, brick paving 2 m; facades are 8 m wide at 128 px per metre.
"""
import math
import os

import cv2
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "source_assets", "textures")
RNG = np.random.default_rng(7)


def tile_noise(size, scale, amount):
    """Soft noise that repeats at the tile edge."""
    small = RNG.normal(0.0, 1.0, (size // scale, size // scale)).astype(np.float32)
    big = cv2.resize(small, (size, size), interpolation=cv2.INTER_CUBIC)
    big = np.roll(np.roll(big, size // 2, 0), size // 2, 1) * 0.5 + big * 0.5
    return big * amount


def asphalt():
    size = 1024
    base = np.full((size, size), 62.0, np.float32)
    base += tile_noise(size, 64, 5.0) + tile_noise(size, 8, 4.0) + RNG.normal(0.0, 7.0, (size, size))
    stones = RNG.random((size, size)) > 0.985
    base[stones] += 38.0
    img = np.clip(base, 0, 255).astype(np.uint8)
    return cv2.merge([img, img, np.clip(img.astype(np.int16) + 2, 0, 255).astype(np.uint8)])


PX_M = 128  # facade pixels per metre
FACADE_COLOURS = {  # name: wall colour as (r, g, b)
    "sage": (150, 176, 152),
    "salmon": (224, 152, 132),
    "red": (176, 86, 72),
    "bluegrey": (150, 172, 188),
    "mustard": (224, 182, 92),
    "cream": (234, 224, 202),
    "pink": (234, 192, 182),
    "white": (236, 236, 230),
}
FRAME = (244, 244, 240)
GLASS_TOP, GLASS_BOTTOM = (120, 140, 150), (52, 62, 70)


def plaster(width, height, rgb):
    img = np.empty((height, width, 3), np.float32)
    img[:] = rgb[::-1]
    size = max(width, height)
    img += (tile_noise(size, 128, 5.0)[:height, :width] + RNG.normal(0.0, 2.0, (height, width)))[..., None]
    return img


def window(img, x0, y0, x1, y1, bars=(2, 2)):
    """White-framed sash window with glazing bars, top-left origin in pixels."""
    f = 9
    img[y0 - f - 5 : y1 + f + 14, x0 - f - 5 : x1 + f + 5] *= 0.9  # reveal shadow
    img[y0 - f : y1 + f, x0 - f : x1 + f] = FRAME[::-1]
    shade = np.linspace(0.0, 1.0, y1 - y0, dtype=np.float32)[:, None, None]
    top, bottom = np.array(GLASS_TOP[::-1], np.float32), np.array(GLASS_BOTTOM[::-1], np.float32)
    img[y0:y1, x0:x1] = top * (1 - shade) + bottom * shade
    for i in range(1, bars[0]):
        x = x0 + (x1 - x0) * i // bars[0]
        img[y0:y1, x - 2 : x + 2] = FRAME[::-1]
    for i in range(1, bars[1]):
        y = y0 + (y1 - y0) * i // bars[1]
        img[y - 3 : y + 3, x0:x1] = FRAME[::-1]
    img[y1 + f : y1 + f + 9, x0 - f - 8 : x1 + f + 8] = np.array(FRAME[::-1], np.float32) * 0.9  # sill


def facade_upper(rgb):
    """Two bays by two upper floors: 8 m wide, 6.4 m tall."""
    w, h = 8 * PX_M, 1024
    floor = h // 2
    img = plaster(w, h, rgb)
    for level in range(2):
        y = level * floor
        img[y + floor - 14 : y + floor] = np.array(FRAME[::-1], np.float32) * 0.93  # string course
        for bay in range(2):
            cx = bay * w // 2 + w // 4
            window(img, cx - 70, y + int(floor * 0.2), cx + 70, y + int(floor * 0.74))
    return np.clip(img, 0, 255).astype(np.uint8)


def facade_ground(rgb, door_rgb):
    """Street level, 8 m wide and 3.6 m tall: a door and a shop window."""
    w, h = 8 * PX_M, 512
    m = h / 3.6
    img = plaster(w, h, rgb)
    img[: int(0.16 * m)] = np.array(FRAME[::-1], np.float32) * 0.93  # band under the first floor
    img[h - int(0.35 * m) :] *= 0.72  # plinth
    dx0, dx1, dy0 = int(1.0 * PX_M), int(2.05 * PX_M), h - int(2.35 * m)
    img[dy0 - 10 : h, dx0 - 10 : dx1 + 10] = FRAME[::-1]
    img[dy0 + int(0.4 * m) : h - 4, dx0:dx1] = door_rgb[::-1]
    img[dy0 : dy0 + int(0.32 * m), dx0:dx1] = GLASS_BOTTOM[::-1]
    for px in (dx0 + 18, (dx0 + dx1) // 2 + 8):
        img[dy0 + int(0.55 * m) : h - 30, px : px + (dx1 - dx0) // 2 - 26] *= 0.86
    window(img, int(3.3 * PX_M), h - int(2.45 * m), int(7.0 * PX_M), h - int(0.75 * m), bars=(3, 1))
    return np.clip(img, 0, 255).astype(np.uint8)


def brick_paving():
    """Herringbone clay brick, 2 m per tile."""
    size, brick_l, brick_w = 1024, 128, 64
    img = np.zeros((size, size, 3), np.float32)
    tones = [(124, 76, 58), (136, 84, 64), (114, 70, 56), (142, 92, 70), (128, 80, 62)]
    for row in range(-2, size // brick_w + 2):
        for col in range(-2, size // brick_w + 2):
            horizontal = (row + col) % 2 == 0
            if (row - col) % 4 not in (0, 1):
                continue
            x, y = col * brick_w, row * brick_w
            w, h = (brick_l, brick_w) if horizontal else (brick_w, brick_l)
            tone = np.array(tones[RNG.integers(len(tones))][::-1], np.float32) + RNG.normal(0, 4, 3)
            for dx in (-size, 0, size):
                for dy in (-size, 0, size):
                    x0, y0 = x + dx, y + dy
                    xa, xb, ya, yb = max(x0 + 2, 0), min(x0 + w - 2, size), max(y0 + 2, 0), min(y0 + h - 2, size)
                    if xa < xb and ya < yb:
                        img[ya:yb, xa:xb] = tone
    gaps = img.sum(2) == 0
    img[gaps] = (70, 78, 88)
    img += (tile_noise(size, 64, 5.0) + RNG.normal(0.0, 5.0, (size, size)))[..., None]
    return np.clip(img, 0, 255).astype(np.uint8)


def leaves():
    """A cluster of leaves with a cut-out alpha channel."""
    size = 512
    img = np.zeros((size, size, 4), np.uint8)
    for _ in range(420):
        r = size * 0.46 * math.sqrt(RNG.random())
        a = RNG.random() * math.tau
        centre = (int(size / 2 + r * math.cos(a)), int(size / 2 + r * math.sin(a)))
        green = int(RNG.integers(88, 150))
        colour = (int(green * 0.32), green, int(green * 0.62), 255)
        cv2.ellipse(img, centre, (int(RNG.integers(15, 26)), int(RNG.integers(7, 12))), float(RNG.integers(0, 180)),
                    0, 360, colour, -1, cv2.LINE_AA)
    img[..., 3] = np.where(img[..., 3] > 120, 255, 0)
    solid = cv2.blur(img[..., :3], (31, 31))
    empty = img[..., 3] == 0
    img[..., :3][empty] = np.maximum(solid[empty], (26, 84, 48))
    return img


def mountain():
    """Table Mountain backdrop: sandstone cliffs over green slopes with the city at its foot."""
    w, h = 4096, 1024
    img = np.zeros((h, w, 3), np.float32)
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]  # 0 at the skyline
    rock = np.array([96, 104, 112], np.float32)
    slope = np.array([62, 88, 70], np.float32)
    mix = np.clip((v - 0.42) / 0.16, 0.0, 1.0)[..., None]
    img[:] = rock * (1 - mix) + slope * mix
    strata = cv2.resize(RNG.normal(0, 1, (64, 1)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    gullies = cv2.resize(RNG.normal(0, 1, (1, 160)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    rough = cv2.resize(RNG.normal(0, 1, (128, 512)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    img += ((strata * 9.0 + gullies * 16.0) * (1 - mix[..., 0]) + rough * 7.0)[..., None]
    town = v[:, 0] > 0.86
    count = int(town.sum())
    speck = (RNG.random((count // 6 + 1, w // 6)) > 0.55).astype(np.float32)
    speck = cv2.resize(speck, (w, count), interpolation=cv2.INTER_NEAREST)[..., None]
    img[town] = img[town] * (1 - speck * 0.8) + np.array([176, 176, 170], np.float32) * speck * 0.8
    return np.clip(img, 0, 255).astype(np.uint8)


def speed_sign(limit):
    size = 256
    img = np.zeros((size, size, 4), np.uint8)
    cv2.circle(img, (128, 128), 124, (40, 30, 200, 255), -1, cv2.LINE_AA)
    cv2.circle(img, (128, 128), 92, (250, 250, 250, 255), -1, cv2.LINE_AA)
    text = str(limit)
    tw, th = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, 2.9, 9)[0]
    cv2.putText(img, text, (128 - tw // 2, 128 + th // 2), cv2.FONT_HERSHEY_DUPLEX, 2.9, (20, 20, 20, 255), 9, cv2.LINE_AA)
    return img


def roof():
    size = 512
    base = np.full((size, size), 96.0, np.float32) + tile_noise(size, 64, 8.0) + RNG.normal(0.0, 4.0, (size, size))
    img = np.clip(base, 0, 255).astype(np.uint8)
    return cv2.merge([img, img, img])


def main():
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if old.startswith("facade_") or old == "paving.png":
            os.remove(os.path.join(OUT, old))
    cv2.imwrite(os.path.join(OUT, "asphalt.png"), asphalt())
    cv2.imwrite(os.path.join(OUT, "brick_paving.png"), brick_paving())
    cv2.imwrite(os.path.join(OUT, "roof.png"), roof())
    cv2.imwrite(os.path.join(OUT, "leaves.png"), leaves())
    cv2.imwrite(os.path.join(OUT, "mountain.png"), mountain())
    cv2.imwrite(os.path.join(OUT, "sign_60.png"), speed_sign(60))
    doors = [(38, 78, 60), (120, 44, 38), (44, 60, 92), (96, 70, 48)]
    for i, (name, rgb) in enumerate(FACADE_COLOURS.items()):
        cv2.imwrite(os.path.join(OUT, f"facade_{name}_upper.png"), facade_upper(rgb))
        cv2.imwrite(os.path.join(OUT, f"facade_{name}_ground.png"), facade_ground(rgb, doors[i % len(doors)]))
    print("wrote", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
