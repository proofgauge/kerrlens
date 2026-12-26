"""Independent capture criterion for Schwarzschild image-plane samples."""

from dataclasses import replace

import numpy as np
import pytest

from kerrlens import get_preset, trace_scene
from kerrlens.cli import main
from kerrlens.studio import render_api_response


@pytest.mark.parametrize("w,h,distance", [(96, 54, 40), (107, 61, 18), (80, 45, 11)])
def test_capture_count_from_conserved_angular_momentum(w, h, distance):
    cfg = replace(get_preset("einstein-ring").config, distance_rs=distance)
    r = 2 * distance
    x = np.arange(w) + 0.5 - w / 2
    y = np.arange(h) + 0.5 - h / 2
    pitch = 2 * np.tan(np.deg2rad(cfg.fov_deg / 2)) / h
    rho2 = (x[None, :] ** 2 + y[:, None] ** 2) * pitch**2
    # Unit launch velocity gives L^2 = r^2 sin^2(theta), E^2 = 1 - 2L^2/r^3.
    angular2 = r * r * rho2 / (1 + rho2)
    impact2 = angular2 / (1 - 2 * angular2 / r**3)
    image, stats = trace_scene(cfg, w, h)
    assert stats["captured_pixels"] == np.count_nonzero(impact2 < 27)
    assert stats["escaped_pixels"] + stats["captured_pixels"] == w * h
    assert stats["unresolved_pixels"] == stats["opaque_pixels"] == 0
    reference, _ = trace_scene(replace(cfg, max_steps=800), w, h)
    np.testing.assert_array_equal(image, reference)


def test_incomplete_rays_do_not_sample_background():
    cfg = replace(get_preset("einstein-ring").config, distance_rs=40, max_steps=210)
    image, stats = trace_scene(cfg, 96, 54)
    assert stats["unresolved_pixels"] == 5116
    assert stats["captured_pixels"] == 68
    assert stats["escaped_pixels"] == 0
    assert not image.any()


@pytest.mark.parametrize("angle", [0, 90, 180])
def test_each_pixel_has_exactly_one_outcome(angle):
    cfg = replace(get_preset("gargantua-edge").config, inclination_deg=angle)
    _, stats = trace_scene(cfg, 63, 35)
    assert sum(n for key, n in stats.items() if key in {
        "captured_pixels", "escaped_pixels", "unresolved_pixels", "opaque_pixels",
    }) == 63 * 35


@pytest.mark.parametrize("key,value", [
    ("spin", "nan"), ("spin", "1"), ("inclination", "-1"), ("inclination", "inf"),
    ("distance", "0"), ("temp", "nan"),
])
def test_invalid_studio_and_cli_inputs_before_render(key, value, tmp_path):
    with pytest.raises(ValueError):
        render_api_response({key: [value]})
    out = tmp_path / "prior.png"
    out.write_bytes(b"prior")
    with pytest.raises(SystemExit) as exc:
        main(["render", "--" + key, value, "--out", str(out)])
    assert exc.value.code == 2
    assert out.read_bytes() == b"prior"
