import numpy as np
from pathlib import Path
from PIL import Image

import build_viral_short as bvs


def test_spiral_maps_and_lut_shapes_and_ranges():
    phase_base, r_map = bvs._build_spiral_maps()
    lut = bvs._build_spiral_lut()

    assert phase_base.shape == (bvs.H, bvs.W)
    assert r_map.shape == (bvs.H, bvs.W)
    assert phase_base.min() >= 0.0 and phase_base.max() < 1.0
    assert r_map[bvs.CY, bvs.CX] == 0.0
    assert lut.shape == (256, 3) and lut.dtype == np.uint8


def test_prepare_target_galaxy_centers_core_and_size(tmp_path):
    src = tmp_path / "synthetic_galaxy.jpg"
    arr = np.zeros((1920, 1425, 3), dtype=np.uint8)
    # Draw bright synthetic core off-center at (680, 760)
    yy, xx = np.mgrid[0:1920, 0:1425]
    glow = np.exp(-(((xx - 680) ** 2 + (yy - 760) ** 2) / (2 * 65.0 ** 2)))
    arr[:, :, 0] = np.clip(glow * 255, 0, 255).astype(np.uint8)
    arr[:, :, 1] = np.clip(glow * 230, 0, 255).astype(np.uint8)
    arr[:, :, 2] = np.clip(glow * 190, 0, 255).astype(np.uint8)
    Image.fromarray(arr).save(src)

    out = tmp_path / "centered.jpg"
    res_np, info = bvs._prepare_target_galaxy(src, out)

    assert out.exists()
    assert res_np.shape == (bvs.H, bvs.W, 3)
    # Brightest centered core should land close to (CX, CY)
    lum = res_np.mean(axis=2)
    ry, rx = np.unravel_index(np.argmax(lum), lum.shape)
    assert abs(rx - bvs.CX) <= 5
    assert abs(ry - bvs.CY) <= 5


def test_group_chunks_bridges_timing():
    words = [
        {"word": "Lock", "start": 0.1, "end": 0.4},
        {"word": "eyes", "start": 0.45, "end": 0.7},
        {"word": "here", "start": 0.75, "end": 1.0},
        {"word": "now", "start": 1.2, "end": 1.5},
    ]
    chunks = bvs._group_chunks(words, max_words=3)
    assert len(chunks) == 2
    assert chunks[0]["start"] == 0.1
    assert chunks[0]["end"] == 1.2
    assert len(chunks[0]["words"]) == 3
