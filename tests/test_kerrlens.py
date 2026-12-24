"""Comprehensive test suite for kerrlens general-relativistic physics, rendering, CLI, and studio."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from kerrlens import (
    PRESET_ORDER,
    PRESETS,
    blackbody_rgb,
    compute_metrics,
    get_preset,
    integrate_binet_geodesic,
    kerr_horizon_radius,
    kerr_isco_radius,
    kerr_photon_orbit_radius,
    kerr_shadow_shift,
    novikov_thorne_temperature,
    render_demo_gif,
    render_frame,
    render_proof_sheet,
    trace_scene,
)
from kerrlens.cli import main as cli_main
from kerrlens.physics import (
    SCHWARZSCHILD_PHOTON_SPHERE,
    SCHWARZSCHILD_RADIUS,
    SCHWARZSCHILD_SHADOW_RADIUS,
)
from kerrlens.studio import build_studio_html, render_api_response

# --- Analytical General Relativity Tests ---


def test_schwarzschild_fundamental_radii() -> None:
    """Verify r_s = 2M, photon sphere r_ph = 1.5 r_s = 3M, and shadow radius sqrt(27) M."""
    assert pytest.approx(2.0) == SCHWARZSCHILD_RADIUS
    assert pytest.approx(1.5 * SCHWARZSCHILD_RADIUS) == SCHWARZSCHILD_PHOTON_SPHERE
    assert pytest.approx(math.sqrt(27.0)) == SCHWARZSCHILD_SHADOW_RADIUS
    assert kerr_horizon_radius(0.0) == pytest.approx(2.0)
    assert kerr_photon_orbit_radius(0.0) == pytest.approx(3.0)
    assert kerr_isco_radius(0.0) == pytest.approx(6.0)


def test_kerr_isco_monotonically_decreases_with_spin() -> None:
    """Prograde Kerr ISCO must strictly decrease from 6M (a*=0) toward 1M (a*->1)."""
    spins = [0.0, 0.25, 0.5, 0.75, 0.9, 0.95, 0.998]
    iscos = [kerr_isco_radius(a) for a in spins]
    for prev, nxt in zip(iscos[:-1], iscos[1:], strict=True):
        assert nxt < prev
    # Known exact Bardeen-Press-Teukolsky benchmarks
    assert kerr_isco_radius(0.0) == pytest.approx(6.0, rel=1e-6)
    assert kerr_isco_radius(0.95) == pytest.approx(1.9372, rel=1e-3)
    assert kerr_isco_radius(0.998) == pytest.approx(1.2369, rel=1e-3)


def test_kerr_horizon_and_photon_orbit_monotonic() -> None:
    """Event horizon r_+ and prograde photon orbit r_ph,+ shrink with increasing spin."""
    assert kerr_horizon_radius(0.998) < kerr_horizon_radius(0.5) < kerr_horizon_radius(0.0)
    assert kerr_photon_orbit_radius(0.998) < kerr_photon_orbit_radius(0.5) < kerr_photon_orbit_radius(0.0)
    assert kerr_shadow_shift(0.0, 90.0) == pytest.approx(0.0)
    assert kerr_shadow_shift(0.998, 90.0) > kerr_shadow_shift(0.5, 90.0) > 0.0
    assert kerr_shadow_shift(0.998, 0.0) == pytest.approx(0.0)


def test_binet_geodesic_critical_shadow_radius() -> None:
    """Exact RK4 Binet solver captures rays with b < sqrt(27) M and escapes rays with b > sqrt(27) M."""
    b_crit = math.sqrt(27.0)
    cap_in, r_min_in, _, _, _ = integrate_binet_geodesic(b_crit - 0.15)
    cap_out, r_min_out, defl_out, _, _ = integrate_binet_geodesic(b_crit + 0.15)
    assert cap_in is True
    assert r_min_in == pytest.approx(SCHWARZSCHILD_RADIUS)
    assert cap_out is False
    assert r_min_out > SCHWARZSCHILD_PHOTON_SPHERE
    assert defl_out > 1.5  # Strong-field deflection well over 90 deg near photon sphere


def test_binet_weak_field_einstein_deflection() -> None:
    """In the weak field (b >> r_s), deflection matches Einstein's 4GM/(c^2 b) = 2 r_s / b."""
    b = 30.0
    captured, _, deflection, _, _ = integrate_binet_geodesic(b, r_start=400.0, steps=2400)
    assert captured is False
    # Exact 2PN Schwarzschild deflection: 4M/b + (15*pi/4)*(M/b)^2
    expected_2pn = (2.0 * SCHWARZSCHILD_RADIUS / b) + (15.0 * math.pi / 4.0) / (b * b)
    assert deflection == pytest.approx(expected_2pn, rel=0.02)


def test_novikov_thorne_temperature_profile() -> None:
    """Novikov-Thorne T(r) vanishes at/below r_ISCO, peaks at (49/36)*r_ISCO, and decays ~r^(-3/4)."""
    r_isco = 6.0
    peak_k = 8000.0
    r_peak = (49.0 / 36.0) * r_isco
    radii = np.array([4.0, r_isco, r_peak, 15.0, 30.0])
    temps = novikov_thorne_temperature(radii, r_isco=r_isco, peak_temp_k=peak_k)
    assert temps[0] == 0.0
    assert temps[1] == 0.0
    assert temps[2] == pytest.approx(peak_k, rel=1e-4)
    assert temps[3] < temps[2]
    assert temps[4] < temps[3]


def test_blackbody_rgb_ordering() -> None:
    """Cool plasma is red-dominant; hot plasma is blue-white."""
    cols = blackbody_rgb(np.array([2000.0, 6500.0, 18000.0]))
    assert cols.shape == (3, 3)
    assert cols[0, 0] > cols[0, 2]  # 2000 K red > blue
    assert cols[2, 2] >= cols[2, 0]  # 18000 K blue >= red


# --- Ray-Tracing & Relativistic Doppler Beaming Tests ---


def test_doppler_beaming_approaching_side_brighter_than_receding() -> None:
    """Relativistic g^4 Doppler beaming makes the approaching (left) half brighter than receding (right)."""
    cfg = get_preset("gargantua-edge").config
    _, stats_on = trace_scene(cfg, width=160, height=90)
    _, stats_off = trace_scene(replace(cfg, doppler_beaming=False), width=160, height=90)

    assert stats_on["doppler_asymmetry"] > 1.35
    assert stats_on["left_mean_lum"] > stats_on["right_mean_lum"]
    assert stats_on["doppler_asymmetry"] > stats_off["doppler_asymmetry"]


def test_shadow_captured_and_photon_ring_present() -> None:
    """Black hole casts a real non-zero shadow and produces secondary lensed crossings."""
    cfg = get_preset("gargantua-edge").config
    rgb, stats = trace_scene(cfg, width=160, height=90)
    assert rgb.shape == (90, 160, 3)
    assert rgb.dtype == np.uint8
    assert 0.01 < stats["shadow_fraction"] < 0.45
    assert stats["photon_ring_pixels"] > 0


@pytest.mark.parametrize("preset_key", PRESET_ORDER)
def test_all_six_presets_render_cleanly(preset_key: str) -> None:
    """Every declarative preset renders non-blank RGB frames with valid metrics."""
    spec = get_preset(preset_key)
    m = compute_metrics(spec.config)
    assert m.r_shadow > 4.5
    img, stats = render_frame(spec.config, width=128, height=72, show_hud=True)
    assert img.size == (128, 72)
    arr = np.asarray(img)
    assert arr.max() > 120
    assert stats["shadow_fraction"] > 0.005


def test_unknown_preset_raises_key_error() -> None:
    with pytest.raises(KeyError, match="Unknown preset"):
        get_preset("nonexistent-hole")


# --- Proof Sheet, Demo GIF, CLI, and Studio Tests ---


def test_proof_sheet_and_demo_gif_generation(tmp_path: Path) -> None:
    sheet_path = render_proof_sheet(tmp_path / "sheet.png", panel_width=160, panel_height=96)
    assert sheet_path.is_file()
    assert sheet_path.stat().st_size > 5_000

    gif_path = render_demo_gif(tmp_path / "demo.gif", width=160, height=90, frames=4, fps=8)
    assert gif_path.is_file()
    assert gif_path.stat().st_size > 2_000


def test_cli_list_metrics_and_render(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["list"]) == 0
    out_list = capsys.readouterr().out
    for key in PRESET_ORDER:
        assert key in out_list

    assert cli_main(["metrics", "--preset", "extreme-kerr", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["spin"] == pytest.approx(0.998)
    assert data["r_isco"] < 1.3

    out_png = tmp_path / "frame.png"
    assert cli_main(["render", "--preset", "einstein-ring", "--width", "128", "--height", "72", "--out", str(out_png)]) == 0
    assert out_png.is_file()


def test_studio_html_and_api_render() -> None:
    html = build_studio_html()
    assert "KERRLENS STUDIO" in html
    assert "gargantua-edge" in html
    assert "doppler" in html

    resp = render_api_response(
        {
            "preset": ["gargantua-edge"],
            "spin": ["0.92"],
            "inclination": ["80"],
            "distance": ["15"],
            "temp": ["6500"],
            "doppler": ["1"],
            "width": ["160"],
            "height": ["90"],
        }
    )
    assert resp["preset"] == "gargantua-edge"
    assert len(resp["image_b64"]) > 100
    assert resp["metrics"]["spin"] == pytest.approx(0.92)
    assert resp["stats"]["doppler_asymmetry"] > 1.0
    assert len(PRESETS) == 6
