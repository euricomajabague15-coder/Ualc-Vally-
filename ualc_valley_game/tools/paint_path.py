"""Paints dirt paths onto the campus picture wherever tools/path_mask.png is white.

To change the path, edit path_mask.png (white = dirt, black = nothing) and run build_campus.py again.
"""
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

MASK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "path_mask.png")


def paint_path(rgb, seed=7):
    """rgb: HxWx3 uint8 array of the finished map. Returns it with the dirt path painted on."""
    if not os.path.exists(MASK):
        return rgb
    mask = np.asarray(Image.open(MASK).convert("L").resize((rgb.shape[1], rgb.shape[0]))) > 127
    if not mask.any():
        return rgb
    rng = np.random.default_rng(seed)
    h, w = mask.shape
    out = rgb.astype(np.float32)

    def blobs(sigma, amp):
        n = ndi.gaussian_filter(rng.standard_normal((h, w)).astype(np.float32), sigma)
        return n / (n.std() + 1e-6) * amp

    dirt = np.zeros((h, w, 3), np.float32)
    dirt[:] = (168, 130, 86)
    tone = blobs(14, 9) + blobs(5, 6) + blobs(1.5, 4)
    dirt += tone[..., None]
    dirt[..., 0] += blobs(30, 6)                                       # warmer and cooler patches
    inside = ndi.distance_transform_edt(mask)
    centre = np.clip((inside - 6) / 40.0, 0, 1)
    dirt += (centre * 10)[..., None]                                   # worn, lighter middle
    rim = (inside <= 5) & mask
    soft = (inside > 5) & (inside <= 11) & mask
    dirt[rim] = np.array((112, 82, 52)) + tone[rim][:, None] * 0.5     # darker packed edge
    k = np.clip((11 - inside) / 6.0, 0, 1)[soft]
    dirt[soft] = dirt[soft] * (1 - k[:, None] * 0.35) + np.array((112, 82, 52)) * (k[:, None] * 0.35)
    pebble = (rng.random((h, w)) < 0.0035) & mask & (inside > 4)       # small stones
    pebble = ndi.binary_dilation(pebble, iterations=1) & mask
    shade = rng.random((h, w)) < 0.5
    dirt[pebble & shade] = (196, 172, 132)
    dirt[pebble & ~shade] = (112, 90, 64)
    out[mask] = dirt[mask]
    edge = ndi.binary_dilation(mask, iterations=4) & ~mask             # grass creeping in / dirt crumbs
    crumbs = edge & (rng.random((h, w)) < 0.35)
    out[crumbs] = out[crumbs] * 0.55 + np.array((150, 116, 78)) * 0.45
    return np.clip(out, 0, 255).astype(np.uint8)
