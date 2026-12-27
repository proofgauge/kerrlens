"""Rendering, telemetry HUD overlay, 3x2 proof sheet, and animated demo GIF generation."""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from kerrlens import _gif
from kerrlens._output import staged_image
from kerrlens.physics import SpacetimeConfig, compute_metrics, trace_scene
from kerrlens.presets import PRESET_ORDER, PRESETS, get_preset

_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a crisp TrueType font if available, falling back cleanly to PIL default."""
    ordered = [p for p in _FONT_CANDIDATES if ("Bold" in p) == bold] + list(_FONT_CANDIDATES)
    for path in ordered:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _captions(cfg: SpacetimeConfig) -> tuple[str, str | None]:
    spec = PRESETS.get(cfg.name)
    if spec is None:
        return cfg.name.upper(), None
    # The stock captions describe a particular view, including its spin,
    # viewing angle and disk. Keep them only when those settings still match.
    fields = ("spin", "inclination_deg", "disk_enabled")
    if cfg.disk_enabled:
        fields += ("disk_temp_k", "doppler_beaming")
    if all(getattr(cfg, field) == getattr(spec.config, field) for field in fields):
        return spec.title, spec.subtitle
    title = "SCHWARZSCHILD LENS" if cfg.spin == 0 else "KERR LENS"
    if cfg.binary_separation_m > 0:
        title = "BINARY LENS"
    disk = f"Disk {cfg.disk_temp_k:g} K" if cfg.disk_enabled else "No accretion disk"
    return title, f"{spec.key} preset · {disk}"


def _first_that_fits(draw, font, available: int, *choices: str) -> str:
    for text in choices:
        if draw.textbbox((0, 0), text, font=font)[2] <= available:
            return text
    return ""


def _fit_title(draw, font, available: int, text: str) -> str:
    if _first_that_fits(draw, font, available, text):
        return text
    # Bound the search even for long user-supplied titles.
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        if _first_that_fits(draw, font, available, text[:mid] + "..."):
            low = mid
        else:
            high = mid - 1
    prefix = text[:low].rstrip()
    if low < len(text) and not text[low].isspace() and " " in prefix:
        prefix = prefix.rsplit(" ", 1)[0]
    return prefix + "..." if prefix else ""


def _draw_hud(
    img: Image.Image,
    cfg: SpacetimeConfig,
    stats: dict[str, float],
    title: str | None = None,
    subtitle: str | None = None,
) -> Image.Image:
    """Draw a clean, non-overlapping translucent GR telemetry HUD on the image."""
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    scale = max(0.75, min(1.35, w / 640.0, h / 180.0))
    f_title = _load_font(int(14 * scale), bold=True)
    f_sub = _load_font(int(10.5 * scale), bold=False)
    f_hud = _load_font(int(10.5 * scale), bold=False)

    m = compute_metrics(cfg)
    pad = int(10 * scale)
    available = w - 4 * pad
    strip_h = int(24 * scale)
    y0 = h - strip_h - pad

    if not cfg.disk_enabled:
        doppler_tag = "Pure Lens"
    elif not cfg.doppler_beaming:
        doppler_tag = "Doppler off"
    else:
        doppler_tag = f"Doppler on · L/R {stats['doppler_asymmetry']:.2f}x"
    spin = f"a*={m.spin:.3f}" if round(m.spin, 3) == m.spin else f"a*={m.spin:g}"
    inc = f"inc={m.inclination_deg:g} deg"
    dist = f"D={m.distance_rs:.1f} r_s" if round(m.distance_rs, 1) == m.distance_rs else f"D={m.distance_rs:g} r_s"
    fields = (spin, f"r_ISCO={m.r_isco:.2f}M", f"r_sh={m.r_shadow:.2f}M", inc, dist, doppler_tag)
    # Remove whole fields instead of cutting a value or its unit in half.
    hud_line = _first_that_fits(
        draw, f_hud, available, "  |  ".join(fields), "  ".join(fields),
        f"{spin}  {inc}  {dist}  {doppler_tag}", f"{spin}  {inc}  {doppler_tag}",
        f"{spin}  {inc}", spin,
    )
    if y0 < pad:
        hud_line = ""

    # Top-left title pill
    title = _fit_title(draw, f_title, available, title or "")
    top_space = (y0 if hud_line else h) - 2 * pad
    if title and top_space >= int(22 * scale):
        if subtitle and top_space >= int(34 * scale):
            subtitle = _first_that_fits(draw, f_sub, available, subtitle)
        else:
            subtitle = None
        top_h = int((34 if subtitle else 22) * scale)
        widest = max(draw.textlength(title, font=f_title), draw.textlength(subtitle or "", font=f_sub))
        top_w = min(w - 2 * pad, max(int(360 * scale), math.ceil(widest) + 2 * pad))
        draw.rounded_rectangle(
            [pad, pad, pad + top_w, pad + top_h],
            radius=int(6 * scale),
            fill=(8, 11, 18, 185),
            outline=(90, 120, 165, 110),
            width=1,
        )
        draw.text((pad + int(10 * scale), pad + int(4 * scale)), title, font=f_title, fill=(242, 246, 255, 255))
        if subtitle:
            draw.text(
                (pad + int(10 * scale), pad + int(20 * scale)),
                subtitle,
                font=f_sub,
                fill=(165, 185, 215, 235),
            )

    # Bottom full-width compact telemetry strip
    if hud_line:
        draw.rounded_rectangle(
            [pad, y0, w - pad, y0 + strip_h],
            radius=int(5 * scale),
            fill=(8, 11, 18, 195),
            outline=(80, 105, 145, 105),
            width=1,
        )
        draw.text(
            (2 * pad, y0 + int(6 * scale)), hud_line,
            font=f_hud, fill=(220, 232, 248, 245),
        )

    composed = Image.alpha_composite(img.convert("RGBA"), overlay)
    return composed.convert("RGB")


def render_frame(
    cfg: SpacetimeConfig,
    width: int = 640,
    height: int = 360,
    show_hud: bool = True,
    title: str | None = None,
    subtitle: str | None = None,
) -> tuple[Image.Image, dict[str, float]]:
    """Ray-trace a single frame and optionally apply the telemetry HUD."""
    rgb, stats = trace_scene(cfg, width=width, height=height)
    img = Image.fromarray(rgb, mode="RGB")
    if show_hud:
        auto_title, auto_subtitle = _captions(cfg)
        t_label = title if title is not None else auto_title
        s_label = subtitle if subtitle is not None else auto_subtitle
        img = _draw_hud(img, cfg, stats, title=t_label, subtitle=s_label)
    return img, stats


def render_proof_sheet(
    out_path: str | Path,
    panel_width: int = 620,
    panel_height: int = 360,
) -> Path:
    """Render all 6 presets into a museum-grade 3x2 comparison proof sheet."""
    dest = Path(out_path)
    with staged_image(dest, ".png") as pending:
        _proof_sheet(panel_width, panel_height).save(pending, format="PNG", optimize=True)
    return dest


def _proof_sheet(panel_width: int, panel_height: int) -> Image.Image:
    cols, rows = 3, 2
    gap = 14
    header_h = 62
    footer_h = 26
    total_w = cols * panel_width + (cols + 1) * gap
    total_h = header_h + rows * panel_height + (rows + 1) * gap + footer_h

    sheet = Image.new("RGB", (total_w, total_h), (7, 9, 14))
    draw = ImageDraw.Draw(sheet)

    f_hdr = _load_font(22, bold=True)
    f_sub = _load_font(12, bold=False)
    f_ftr = _load_font(11, bold=False)

    available = total_w - 2 * gap
    heading = _first_that_fits(
        draw, f_hdr, available,
        "KERRLENS v1.0  —  GENERAL-RELATIVISTIC BLACK HOLE RAY-TRACER",
        "KERRLENS  ·  BLACK HOLE VIEWS", "KERRLENS",
    )
    subheading = _first_that_fits(
        draw, f_sub, available,
        "Vectorized NumPy RK4 Null Geodesics  ·  Kerr Bardeen-Press-Teukolsky ISCO  ·  Novikov-Thorne Disk  ·  g^4 Relativistic Doppler Beaming",
        "Six views of gravitational lensing", "Six views",
    )
    draw.text((gap, 12), heading, font=f_hdr, fill=(242, 247, 255))
    draw.text((gap, 40), subheading, font=f_sub, fill=(148, 172, 206))

    for idx, key in enumerate(PRESET_ORDER):
        spec = get_preset(key)
        panel, _ = render_frame(
            spec.config,
            width=panel_width,
            height=panel_height,
            show_hud=True,
            title=spec.title,
            subtitle=spec.subtitle,
        )
        r_idx = idx // cols
        c_idx = idx % cols
        x = gap + c_idx * (panel_width + gap)
        y = header_h + gap + r_idx * (panel_height + gap)
        sheet.paste(panel, (x, y))
        draw.rectangle(
            [x - 1, y - 1, x + panel_width, y + panel_height],
            outline=(45, 58, 82),
            width=1,
        )

    footer = _first_that_fits(
        draw, f_ftr, available,
        "proofgauge/kerrlens  ·  Geometric units G = c = M = 1 (r_s = 2M, r_sh = sqrt(27) M ~= 5.20M)  ·  MIT License",
        "proofgauge/kerrlens  ·  G = c = M = 1  ·  MIT License", "MIT License",
    )
    draw.text((gap, total_h - footer_h + 6), footer, font=f_ftr, fill=(118, 136, 166))

    return sheet


def render_demo_gif(
    out_path: str | Path,
    preset: str = "gargantua-edge",
    width: int = 480,
    height: int = 270,
    frames: int = 36,
    fps: int = 10,
) -> Path:
    """Render a smooth looping inclination & orbital flyby GIF (< 8 MB)."""
    _gif.validate(frames, fps)
    return _gif.save(out_path, _flyby(preset, width, height, frames), fps)


def _flyby(preset: str, width: int, height: int, frames: int) -> Iterator[Image.Image]:
    spec = get_preset(preset)
    base = spec.config

    for i in range(frames):
        t = 2.0 * math.pi * (i / float(frames))
        # Smooth camera inclination wave + orbital azimuth sweep + rotating plasma
        inc = max(12.0, min(88.5, base.inclination_deg - 10.0 * (1.0 - math.cos(t))))
        az = base.azimuth_deg + 16.0 * math.sin(t)
        dist = base.distance_rs - 1.2 * math.sin(t)
        phase = base.disk_phase + t
        frame_cfg = replace(
            base,
            inclination_deg=inc,
            azimuth_deg=az,
            distance_rs=dist,
            disk_phase=phase,
        )
        img, _ = render_frame(
            frame_cfg,
            width=width,
            height=height,
            show_hud=True,
            title=spec.title,
            subtitle="Relativistic Flyby · RK4 Null Geodesics",
        )
        yield img.convert("P", palette=Image.Palette.ADAPTIVE, colors=220)
