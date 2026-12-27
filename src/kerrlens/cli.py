"""Command-line interface for kerrlens."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, replace
from pathlib import Path

from kerrlens._output import staged_image
from kerrlens.physics import compute_metrics, integrate_binet_geodesic
from kerrlens.presets import PRESET_ORDER, PRESETS, get_preset
from kerrlens.renderer import render_demo_gif, render_frame, render_proof_sheet
from kerrlens.studio import run_studio


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kerrlens",
        description="CPU-only general-relativistic black hole ray-tracer & gravitational lensing simulator.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # list
    sub.add_parser("list", help="List all built-in spacetime presets.")

    ray = sub.add_parser("ray", help="Trace a Schwarzschild light ray and report JSON")
    ray.add_argument("--impact", type=float, required=True, help="Impact parameter in M")
    ray.add_argument("--start", type=float, default=60.0, help="Initial radius in M")
    ray.add_argument("--max-phi", type=float, default=4 * math.pi, help="Angular budget in radians")
    ray.add_argument("--steps", type=int, default=1600)

    # metrics
    p_metrics = sub.add_parser("metrics", help="Print analytical GR metrics for a preset or custom parameters.")
    p_metrics.add_argument("--preset", default="gargantua-edge", choices=PRESET_ORDER)
    p_metrics.add_argument("--spin", type=float, default=None, help="Override Kerr spin a* in [0, 0.998].")
    p_metrics.add_argument("--inclination", type=float, default=None, help="Override inclination (deg).")
    p_metrics.add_argument("--json", action="store_true", help="Output metrics as JSON.")

    # render
    p_render = sub.add_parser("render", help="Ray-trace a single black hole frame to PNG.")
    p_render.add_argument("--preset", default="gargantua-edge", choices=PRESET_ORDER)
    p_render.add_argument("--out", default="kerrlens-frame.png")
    p_render.add_argument("--width", type=int, default=640)
    p_render.add_argument("--height", type=int, default=360)
    p_render.add_argument("--spin", type=float, default=None)
    p_render.add_argument("--inclination", type=float, default=None)
    p_render.add_argument("--distance", type=float, default=None, help="Camera distance in r_s.")
    p_render.add_argument("--temp", type=float, default=None, help="Peak Novikov-Thorne disk temp (K).")
    p_render.add_argument("--max-steps", type=int, help="Per-ray integration budget")
    p_render.add_argument("--no-doppler", action="store_true", help="Disable relativistic g^4 Doppler beaming.")
    p_render.add_argument("--no-hud", action="store_true", help="Omit telemetry HUD overlay.")

    # sheet
    p_sheet = sub.add_parser("sheet", help="Render the 3x2 comparison proof sheet of all 6 presets.")
    p_sheet.add_argument("--out", default="docs/proof-sheet.png")
    p_sheet.add_argument("--panel-width", type=int, default=620)
    p_sheet.add_argument("--panel-height", type=int, default=360)

    # demo
    p_demo = sub.add_parser("demo", help="Render the animated relativistic flyby GIF.")
    p_demo.add_argument("--preset", default="gargantua-edge", choices=PRESET_ORDER)
    p_demo.add_argument("--out", default="docs/demo.gif")
    p_demo.add_argument("--width", type=int, default=480)
    p_demo.add_argument("--height", type=int, default=270)
    p_demo.add_argument("--frames", type=int, default=36)
    p_demo.add_argument("--fps", type=int, default=10)

    # studio
    p_studio = sub.add_parser("studio", help="Launch the interactive dark-mode local web studio.")
    p_studio.add_argument("--host", default="127.0.0.1")
    p_studio.add_argument("--port", type=int, default=8765)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return _execute(args, parser)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


def _execute(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.command == "ray":
        try:
            captured, r_min, bend, phis, _ = integrate_binet_geodesic(
                args.impact, r_start=args.start, max_phi=args.max_phi, steps=args.steps
            )
        except (ValueError, RuntimeError) as exc:
            parser.error(str(exc))
        print(json.dumps({
            "impact_m": args.impact, "start_m": args.start, "max_phi": args.max_phi,
            "steps": args.steps, "captured": captured, "r_min_m": r_min,
            "angle_traveled_rad": float(phis[-1]), "deflection_rad": None if captured else bend,
        }, indent=2, allow_nan=False))
        return 0

    if args.command == "list":
        for key in PRESET_ORDER:
            spec = PRESETS[key]
            c = spec.config
            print(f"{key:16s}  a*={c.spin:.3f}  inc={c.inclination_deg:4.0f} deg  {spec.subtitle}")
        return 0

    if args.command == "metrics":
        cfg = get_preset(args.preset).config
        if args.spin is not None:
            cfg = replace(cfg, spin=args.spin)
        if args.inclination is not None:
            cfg = replace(cfg, inclination_deg=args.inclination)
        m = compute_metrics(cfg)
        if args.json:
            print(json.dumps(asdict(m), indent=2, allow_nan=False))
        else:
            print(f"Preset:                {cfg.name}")
            print(f"Kerr spin a*:          {m.spin:.4f}")
            print(f"Schwarzschild r_s:     {m.r_s:.4f} M")
            print(f"Event horizon r_+:     {m.r_horizon:.4f} M")
            print(f"Prograde photon r_ph:  {m.r_photon_prograde:.4f} M")
            print(f"Kerr ISCO r_ISCO:      {m.r_isco:.4f} M")
            print(f"Shadow radius r_sh:    {m.r_shadow:.4f} M")
            print(f"Shadow shift Delta_x:  {m.shadow_shift_m:.4f} M")
            print(f"Inclination:           {m.inclination_deg:.1f} deg")
        return 0

    if args.command == "render":
        spec = get_preset(args.preset)
        cfg = spec.config
        if args.spin is not None:
            cfg = replace(cfg, spin=args.spin)
        if args.inclination is not None:
            cfg = replace(cfg, inclination_deg=args.inclination)
        if args.distance is not None:
            cfg = replace(cfg, distance_rs=args.distance)
        if args.temp is not None:
            cfg = replace(cfg, disk_temp_k=args.temp)
        if args.max_steps is not None:
            cfg = replace(cfg, max_steps=args.max_steps)
        if args.no_doppler:
            cfg = replace(cfg, doppler_beaming=False)

        out = Path(args.out)
        with staged_image(out, ".png") as pending:
            img, stats = render_frame(cfg, width=args.width, height=args.height, show_hud=not args.no_hud)
            img.save(pending, format="PNG")
        print(
            f"Saved {out} ({args.width}x{args.height})  "
            f"shadow={stats['shadow_fraction'] * 100:.1f}%  "
            f"doppler={stats['doppler_asymmetry']:.2f}x  "
            f"unresolved={stats['unresolved_pixels']}/{args.width * args.height}  "
            f"budget={stats['step_budget']}"
        )
        return 0

    if args.command == "sheet":
        dest = render_proof_sheet(args.out, panel_width=args.panel_width, panel_height=args.panel_height)
        print(f"Saved proof sheet to {dest}")
        return 0

    if args.command == "demo":
        dest = render_demo_gif(
            args.out,
            preset=args.preset,
            width=args.width,
            height=args.height,
            frames=args.frames,
            fps=args.fps,
        )
        size_mb = dest.stat().st_size / (1024.0 * 1024.0)
        print(f"Saved demo GIF to {dest} ({size_mb:.2f} MB)")
        return 0

    if args.command == "studio":
        run_studio(host=args.host, port=args.port)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
