"""kerrlens — First-principles general-relativistic black hole ray-tracer."""

from __future__ import annotations

from kerrlens.physics import (
    SpacetimeConfig,
    SpacetimeMetrics,
    blackbody_rgb,
    compute_metrics,
    integrate_binet_geodesic,
    kerr_horizon_radius,
    kerr_isco_radius,
    kerr_photon_orbit_radius,
    kerr_shadow_shift,
    novikov_thorne_temperature,
    trace_scene,
)
from kerrlens.presets import PRESET_ORDER, PRESETS, PresetSpec, get_preset
from kerrlens.renderer import render_demo_gif, render_frame, render_proof_sheet

__version__ = "1.0.0"

__all__ = [
    "PRESETS",
    "PRESET_ORDER",
    "PresetSpec",
    "SpacetimeConfig",
    "SpacetimeMetrics",
    "__version__",
    "blackbody_rgb",
    "compute_metrics",
    "get_preset",
    "integrate_binet_geodesic",
    "kerr_horizon_radius",
    "kerr_isco_radius",
    "kerr_photon_orbit_radius",
    "kerr_shadow_shift",
    "novikov_thorne_temperature",
    "render_demo_gif",
    "render_frame",
    "render_proof_sheet",
    "trace_scene",
]
