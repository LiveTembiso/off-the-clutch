#!/usr/bin/env python3
"""Draw the tiling world textures used by the street builder.

    python3 tools/make_textures.py

Writes PNGs into source_assets/textures/ (the street model carries its own copies). Sizes follow docs/asset_pipeline.md:
asphalt and paving cover 4 m per tile (256 px per metre); a facade tile covers 8 m by 6.4 m.
"""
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


def paving():
    size = 1024
    base = np.full((size, size), 128.0, np.float32)
    base += tile_noise(size, 128, 6.0) + RNG.normal(0.0, 4.0, (size, size))
    step = size // 8  # 0.5 m slabs
    for i in range(0, size, step):
        base[i : i + 3, :] -= 26.0
    for row in range(8):
        offset = (row % 2) * step // 2
        for i in range(offset, size + offset, step):
            base[row * step : (row + 1) * step, (i % size) : (i % size) + 3] -= 26.0
    img = np.clip(base, 0, 255).astype(np.uint8)
    return cv2.merge([np.clip(img.astype(np.int16) - 8, 0, 255).astype(np.uint8), img, img])


def facade(wall_bgr, frame_bgr):
    """Two bays by two floors: 8 m wide, 6.4 m tall."""
    w, h = 1024, 1024
    img = np.empty((h, w, 3), np.float32)
    img[:] = wall_bgr
    img += (tile_noise(w, 128, 5.0) + RNG.normal(0.0, 2.5, (h, w)))[..., None]
    floor_h, bay_w = h // 2, w // 2
    for floor in range(2):
        y0 = floor * floor_h
        img[y0 : y0 + 10] *= 0.86  # floor band
        for bay in range(2):
            x0 = bay * bay_w
            wx0, wx1 = x0 + int(bay_w * 0.22), x0 + int(bay_w * 0.78)
            wy0, wy1 = y0 + int(floor_h * 0.22), y0 + int(floor_h * 0.74)
            img[wy0 - 8 : wy1 + 8, wx0 - 8 : wx1 + 8] = frame_bgr
            glass = np.linspace(1.0, 0.55, wy1 - wy0, dtype=np.float32)[:, None, None]
            img[wy0:wy1, wx0:wx1] = np.array([105.0, 88.0, 70.0], np.float32) * glass
            mid = (wx0 + wx1) // 2
            img[wy0:wy1, mid - 3 : mid + 3] = frame_bgr
            img[wy1 + 8 : wy1 + 16, wx0 - 14 : wx1 + 14] = np.array(wall_bgr, np.float32) * 0.8  # sill
    return np.clip(img, 0, 255).astype(np.uint8)


def roof():
    size = 512
    base = np.full((size, size), 96.0, np.float32) + tile_noise(size, 64, 8.0) + RNG.normal(0.0, 4.0, (size, size))
    img = np.clip(base, 0, 255).astype(np.uint8)
    return cv2.merge([img, img, img])


def main():
    os.makedirs(OUT, exist_ok=True)
    cv2.imwrite(os.path.join(OUT, "asphalt.png"), asphalt())
    cv2.imwrite(os.path.join(OUT, "paving.png"), paving())
    cv2.imwrite(os.path.join(OUT, "roof.png"), roof())
    walls = {
        "cream": ((196, 214, 226), (235, 238, 240)),
        "white": ((228, 232, 234), (120, 124, 128)),
        "ochre": ((120, 172, 214), (236, 240, 242)),
        "grey": ((168, 166, 160), (60, 62, 66)),
    }
    for name, (wall, frame) in walls.items():
        cv2.imwrite(os.path.join(OUT, f"facade_{name}.png"), facade(wall, frame))
    print("wrote", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
