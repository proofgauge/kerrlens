"""Declarative table of six general-relativistic black hole studio presets."""

from __future__ import annotations

from dataclasses import dataclass

from kerrlens.physics import SpacetimeConfig


@dataclass(frozen=True)
class PresetSpec:
    """Named preset with display metadata and SpacetimeConfig."""

    key: str
    title: str
    subtitle: str
    config: SpacetimeConfig


PRESET_TABLE: tuple[PresetSpec, ...] = (
    PresetSpec(
        key="gargantua-edge",
        title="GARGANTUA EDGE-ON",
        subtitle="Fast Kerr (a*=0.95) · Doppler-beamed disk & photon ring",
        config=SpacetimeConfig(
            name="gargantua-edge",
            spin=0.95,
            inclination_deg=84.0,
            azimuth_deg=0.0,
            distance_rs=15.5,
            fov_deg=35.0,
            disk_enabled=True,
            disk_outer_m=17.5,
            disk_temp_k=5400.0,
            disk_brightness=1.55,
            disk_phase=0.4,
            doppler_beaming=True,
            jet_strength=0.0,
            galaxy_enabled=True,
            galaxy_alignment=0.26,
            galaxy_brightness=0.35,
            star_density=1.0,
            radio_mode=False,
            bloom_strength=0.48,
        ),
    ),
    PresetSpec(
        key="m87-eht-radio",
        title="M87* EHT 230 GHz",
        subtitle="VLBI interferometric beam · Asymmetric bright crescent",
        config=SpacetimeConfig(
            name="m87-eht-radio",
            spin=0.90,
            inclination_deg=24.0,
            azimuth_deg=55.0,
            distance_rs=16.5,
            fov_deg=35.0,
            disk_enabled=True,
            disk_outer_m=12.5,
            disk_temp_k=4600.0,
            disk_brightness=1.80,
            disk_phase=1.1,
            doppler_beaming=True,
            jet_strength=0.0,
            galaxy_enabled=False,
            galaxy_alignment=0.0,
            galaxy_brightness=0.0,
            star_density=0.0,
            radio_mode=True,
            bloom_strength=0.0,
        ),
    ),
    PresetSpec(
        key="einstein-ring",
        title="EINSTEIN RING LENS",
        subtitle="Pure Schwarzschild (a*=0) · Aligned spiral galaxy lens",
        config=SpacetimeConfig(
            name="einstein-ring",
            spin=0.0,
            inclination_deg=90.0,
            azimuth_deg=0.0,
            distance_rs=19.5,
            fov_deg=42.0,
            disk_enabled=False,
            disk_outer_m=14.0,
            disk_temp_k=5500.0,
            disk_brightness=1.0,
            disk_phase=0.0,
            doppler_beaming=False,
            jet_strength=0.0,
            galaxy_enabled=True,
            galaxy_alignment=0.012,
            galaxy_brightness=1.55,
            star_density=1.45,
            radio_mode=False,
            bloom_strength=0.45,
        ),
    ),
    PresetSpec(
        key="polar-quasar",
        title="POLAR QUASAR AGN",
        subtitle="Face-on (15 deg) · Turbulent spiral disk & twin-jet glow",
        config=SpacetimeConfig(
            name="polar-quasar",
            spin=0.88,
            inclination_deg=18.0,
            azimuth_deg=20.0,
            distance_rs=16.5,
            fov_deg=38.0,
            disk_enabled=True,
            disk_outer_m=17.5,
            disk_temp_k=11800.0,
            disk_brightness=1.55,
            disk_phase=2.2,
            doppler_beaming=True,
            jet_strength=2.20,
            galaxy_enabled=True,
            galaxy_alignment=0.30,
            galaxy_brightness=0.30,
            star_density=1.1,
            radio_mode=False,
            bloom_strength=0.52,
        ),
    ),
    PresetSpec(
        key="extreme-kerr",
        title="EXTREME KERR a*=0.998",
        subtitle="Near-extremal spin · D-shaped shadow & fierce blueshift",
        config=SpacetimeConfig(
            name="extreme-kerr",
            spin=0.998,
            inclination_deg=86.0,
            azimuth_deg=0.0,
            distance_rs=14.0,
            fov_deg=35.0,
            disk_enabled=True,
            disk_outer_m=15.5,
            disk_temp_k=10200.0,
            disk_brightness=1.60,
            disk_phase=3.0,
            doppler_beaming=True,
            jet_strength=0.0,
            galaxy_enabled=True,
            galaxy_alignment=0.28,
            galaxy_brightness=0.25,
            star_density=1.0,
            radio_mode=False,
            bloom_strength=0.50,
        ),
    ),
    PresetSpec(
        key="binary-inspiral",
        title="BINARY BH INSPIRAL",
        subtitle="Dual-mass gravitational lens · Circumbinary & tidal bridge",
        config=SpacetimeConfig(
            name="binary-inspiral",
            spin=0.70,
            inclination_deg=74.0,
            azimuth_deg=80.0,
            distance_rs=19.0,
            fov_deg=40.0,
            disk_enabled=True,
            disk_outer_m=20.0,
            disk_temp_k=6000.0,
            disk_brightness=1.45,
            disk_phase=0.9,
            doppler_beaming=True,
            jet_strength=0.0,
            galaxy_enabled=True,
            galaxy_alignment=0.32,
            galaxy_brightness=0.30,
            star_density=1.0,
            radio_mode=False,
            binary_separation_m=6.4,
            binary_mass_ratio=0.68,
            bloom_strength=0.45,
        ),
    ),
)

PRESETS: dict[str, PresetSpec] = {p.key: p for p in PRESET_TABLE}
PRESET_ORDER: tuple[str, ...] = tuple(p.key for p in PRESET_TABLE)


def get_preset(name: str) -> PresetSpec:
    """Look up a preset by key, raising KeyError with valid choices if unknown."""
    if name not in PRESETS:
        valid = ", ".join(PRESET_ORDER)
        raise KeyError(f"Unknown preset {name!r}. Valid presets: {valid}")
    return PRESETS[name]
