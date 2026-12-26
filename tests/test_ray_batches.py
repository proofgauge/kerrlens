"""Check numerical equivalence, strip boundaries and bounded ray storage."""

from dataclasses import replace

import numpy as np
import pytest

from kerrlens import PRESET_ORDER, get_preset, physics, trace_scene


@pytest.mark.parametrize("name", PRESET_ORDER)
def test_all_presets_agree_across_mid_row_splits(name, monkeypatch):
    cfg = get_preset(name).config
    # 37 × 17 = four non-row-aligned batches and a single final pixel.
    pixels, stats = trace_scene(cfg, 37, 17)
    monkeypatch.setattr(physics, "_SINGLE_BATCH_LIMIT", 0)
    monkeypatch.setattr(physics, "_RAYS_PER_BATCH", 157)
    split, split_stats = trace_scene(cfg, 37, 17)
    np.testing.assert_array_equal(split, pixels)
    for key, value in stats.items():
        if key.endswith("_pixels") or key == "step_budget":
            assert split_stats[key] == value
        else:
            assert split_stats[key] == pytest.approx(value, rel=1e-12, abs=1e-15)


def test_default_batch_size_limits_the_working_set_and_keeps_unresolved_rays(monkeypatch):
    sizes = []
    trace = physics._trace_batch

    def capture(cfg, u, v, escape, budget):
        assert u.shape == v.shape
        sizes.append(u.size)
        return trace(cfg, u, v, escape, budget)

    monkeypatch.setattr(physics, "_trace_batch", capture)
    cfg = replace(get_preset("einstein-ring").config, max_steps=1, bloom_strength=0)
    image, stats = trace_scene(cfg, 641, 361)
    assert image.shape == (361, 641, 3)
    assert sum(sizes) == 641 * 361
    assert max(sizes) <= 8192
    assert sizes[-1] < sizes[0]
    assert stats["unresolved_pixels"] == 641 * 361
    assert stats["escaped_pixels"] == 0
    assert not np.any(image)


@pytest.mark.parametrize("shape", [(261, 251, 3), (261, 251, 1), (2, 3, 1)])
def test_blur_reads_across_strips_and_pads_only_image_edges(shape):
    # The final band of a 261 x 251 image is one row high.
    data = np.random.default_rng(317).random(shape)
    sigma = 2.0
    radius = 6
    offsets = np.arange(-radius, radius + 1)
    kernel = np.exp(-0.5 * (offsets / sigma) ** 2)
    kernel /= kernel.sum()
    expected = data
    for axis in (1, 0):
        border = [(0, 0)] * 3
        border[axis] = (radius, radius)
        padded = np.pad(expected, border, mode="edge")
        expected = np.zeros_like(data)
        for k, weight in enumerate(kernel):
            block = [slice(None)] * 3
            block[axis] = slice(k, k + shape[axis])
            expected += weight * padded[tuple(block)]
    np.testing.assert_allclose(physics._gaussian_blur_rgb(data, sigma), expected, rtol=0, atol=1e-15)
