"""First-principles general-relativistic null geodesic ray-tracer & Kerr spacetime physics.

Geometric units G = c = M = 1 throughout (so Schwarzschild radius r_s = 2M = 2.0,
photon sphere r_ph = 1.5 r_s = 3.0M, critical shadow radius r_sh = sqrt(27) M).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

# Fundamental geometric-unit constants (G = c = M = 1)
SCHWARZSCHILD_RADIUS: float = 2.0
SCHWARZSCHILD_PHOTON_SPHERE: float = 3.0
SCHWARZSCHILD_SHADOW_RADIUS: float = math.sqrt(27.0)  # 3 * sqrt(3) * M ~= 5.1961524 M


@dataclass(frozen=True)
class SpacetimeConfig:
    """Declarative spacetime, disk, camera, and rendering configuration."""

    name: str = "gargantua-edge"
    spin: float = 0.95  # Dimensionless Kerr spin a* in [0.0, 0.998]
    inclination_deg: float = 84.0  # Observer angle from +z spin axis (90 = edge-on)
    azimuth_deg: float = 0.0  # Observer azimuth around +z
    distance_rs: float = 16.0  # Camera distance in units of r_s (= 2M)
    fov_deg: float = 34.0  # Vertical field of view (degrees)
    disk_enabled: bool = True
    disk_outer_m: float = 17.0  # Outer accretion disk radius in M
    disk_temp_k: float = 6500.0  # Peak Novikov-Thorne disk temperature (K)
    disk_brightness: float = 1.45  # Radiative emission scale
    disk_phase: float = 0.0  # Azimuthal turbulence phase (radians)
    doppler_beaming: bool = True  # Relativistic g^4 Doppler + gravitational redshift
    jet_strength: float = 0.0  # Blandford-Znajek polar jet core glow
    galaxy_enabled: bool = True  # Lensed background spiral galaxy
    galaxy_alignment: float = 0.22  # Angular offset (rad) behind BH (0 = exact Einstein ring)
    galaxy_brightness: float = 0.55
    star_density: float = 1.0
    radio_mode: bool = False  # EHT 230 GHz VLBI interferometric PSF + false-color
    binary_separation_m: float = 0.0  # >0 enables dual-mass binary black hole lensing
    binary_mass_ratio: float = 0.55  # M2 / M1 for binary mode
    bloom_strength: float = 0.42
    max_steps: int | None = None  # None budgets both the inbound and outbound legs

    def __post_init__(self) -> None:
        if not 0 <= self.spin <= 0.998:
            raise ValueError("spin must be in [0, 0.998]")
        if not 0 <= self.inclination_deg <= 180:
            raise ValueError("inclination must be in [0, 180] degrees")
        if not 0 < self.fov_deg < 180:
            raise ValueError("field of view must be between 0 and 180 degrees")
        if not self.distance_rs > 1 or math.ulp(self.distance_rs * 2) >= 0.65:
            raise ValueError("camera must be outside one Schwarzschild radius at finite precision")
        if not math.isfinite(self.disk_temp_k) or self.disk_temp_k <= 0:
            raise ValueError("disk temperature must be finite and positive")
        if self.max_steps is not None and (
            not isinstance(self.max_steps, int) or self.max_steps <= 0
        ):
            raise ValueError("max_steps must be a positive integer")



@dataclass(frozen=True)
class SpacetimeMetrics:
    """Derived analytical GR quantities for a given SpacetimeConfig."""

    spin: float
    r_s: float
    r_horizon: float
    r_photon_prograde: float
    r_isco: float
    r_shadow: float
    shadow_shift_m: float
    inclination_deg: float
    distance_rs: float
    peak_temp_k: float
    doppler_beaming: bool
    is_binary: bool


def kerr_horizon_radius(spin: float, mass: float = 1.0) -> float:
    """Outer Kerr event horizon radius r_+ = M * (1 + sqrt(1 - a*^2))."""
    a = max(0.0, min(0.998, float(spin)))
    return mass * (1.0 + math.sqrt(max(0.0, 1.0 - a * a)))


def kerr_photon_orbit_radius(spin: float, mass: float = 1.0) -> float:
    """Equatorial prograde Kerr photon orbit r_ph,+ = 2M * [1 + cos((2/3) arccos(-a*))]."""
    a = max(0.0, min(0.998, float(spin)))
    return 2.0 * mass * (1.0 + math.cos((2.0 / 3.0) * math.acos(-a)))


def kerr_isco_radius(spin: float, mass: float = 1.0) -> float:
    """Exact Bardeen-Press-Teukolsky (1972) prograde equatorial ISCO radius."""
    a = max(0.0, min(0.998, float(spin)))
    one_minus_a2 = max(0.0, 1.0 - a * a)
    z1 = 1.0 + (one_minus_a2 ** (1.0 / 3.0)) * (
        ((1.0 + a) ** (1.0 / 3.0)) + ((1.0 - a) ** (1.0 / 3.0))
    )
    z2 = math.sqrt(3.0 * a * a + z1 * z1)
    term = max(0.0, (3.0 - z1) * (3.0 + z1 + 2.0 * z2))
    return mass * (3.0 + z2 - math.sqrt(term))


def kerr_shadow_shift(spin: float, inclination_deg: float, mass: float = 1.0) -> float:
    """Approximate horizontal Kerr shadow centroid shift Delta_x_sh ~= 2 a* M sin(i)."""
    a = max(0.0, min(0.998, float(spin)))
    inc = math.radians(max(0.0, min(180.0, float(inclination_deg))))
    return 2.0 * a * mass * math.sin(inc)


def compute_metrics(cfg: SpacetimeConfig) -> SpacetimeMetrics:
    """Compute analytical GR telemetry for a SpacetimeConfig."""
    a = max(0.0, min(0.998, float(cfg.spin)))
    r_plus = kerr_horizon_radius(a)
    r_ph = kerr_photon_orbit_radius(a)
    r_isco = kerr_isco_radius(a)
    # Effective mean shadow radius shrinks slightly (~3-4%) at extremal spin
    r_sh = SCHWARZSCHILD_SHADOW_RADIUS * (1.0 - 0.038 * a * a)
    shift = kerr_shadow_shift(a, cfg.inclination_deg)
    return SpacetimeMetrics(
        spin=a,
        r_s=SCHWARZSCHILD_RADIUS,
        r_horizon=r_plus,
        r_photon_prograde=r_ph,
        r_isco=r_isco,
        r_shadow=r_sh,
        shadow_shift_m=shift,
        inclination_deg=cfg.inclination_deg,
        distance_rs=cfg.distance_rs,
        peak_temp_k=cfg.disk_temp_k if cfg.disk_enabled else 0.0,
        doppler_beaming=cfg.doppler_beaming,
        is_binary=cfg.binary_separation_m > 0.0,
    )


def integrate_binet_geodesic(
    impact_b: float,
    r_s: float = SCHWARZSCHILD_RADIUS,
    r_start: float = 60.0,
    max_phi: float = 4.0 * math.pi,
    steps: int = 1600,
) -> tuple[bool, float, float, np.ndarray, np.ndarray]:
    """Solve the exact Schwarzschild null geodesic Binet equation via RK4:

        d^2 u / d phi^2 + u = (3 / 2) * r_s * u^2,   u = 1 / r.

    Returns (captured, r_min, deflection_rad, phi_array, r_array).
    Escapes end at infinite radius. Captures end at the horizon and use
    zero as the deflection sentinel. Unfinished rays raise RuntimeError.
    """
    if not all(math.isfinite(v) for v in (impact_b, r_s, r_start, max_phi)):
        raise ValueError("ray parameters must be finite")
    if r_s <= 0 or r_start <= 1.5 * r_s or max_phi <= 0 or steps < 1:
        raise ValueError("start outside the photon sphere with positive r_s, max_phi and steps")
    b = float(impact_b)
    if b < 0:
        raise ValueError("impact_b must be nonnegative")
    if b == 0:
        return True, r_s, 0.0, np.zeros(2), np.array([r_start, r_s])

    # Use w = b/r. Its derivative approaches one on the incoming asymptote.
    k = r_s / b
    w = b / r_start
    disc = 1.0 - w * w * (1.0 - r_s / r_start)
    if disc < -1e-14:
        raise ValueError("incoming ray cannot reach r_start at this impact parameter")
    v = math.sqrt(max(0.0, disc))
    h = max_phi / steps
    phis, radii = [0.0], [r_start]
    turn = 0.0 if v == 0 else None
    r_min = r_start

    def accel(x: float) -> float:
        return 1.5 * k * x * x - x

    def advance(dt: float) -> tuple[float, float]:
        a1 = accel(w)
        v2, a2 = v + dt * a1 / 2, accel(w + dt * v / 2)
        v3, a3 = v + dt * a2 / 2, accel(w + dt * v2 / 2)
        v4, a4 = v + dt * a3, accel(w + dt * v3)
        return (w + dt * (v + 2 * v2 + 2 * v3 + v4) / 6,
                v + dt * (a1 + 2 * a2 + 2 * a3 + a4) / 6)

    def event(component: int, threshold: float, rising: bool = False) -> float:
        # Resolve the event within the current step using the same RK4 map.
        lo, hi = 0.0, h
        for _ in range(45):
            mid = (lo + hi) / 2
            if (advance(mid)[component] < threshold) == rising:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    critical = 0.5 * math.sqrt(27.0) * r_s
    for i in range(steps):
        phi = i * h
        wn, vn = advance(h)
        if not math.isfinite(wn) or not math.isfinite(vn):
            raise RuntimeError("integration diverged, increase steps")
        if wn >= b / r_s:
            if b >= critical:
                raise RuntimeError("unresolved critical ray, increase steps")
            phis.append(phi + event(0, b / r_s, rising=True))
            radii.append(r_s)
            return True, r_s, 0.0, np.asarray(phis), np.asarray(radii)
        if v > 0 >= vn:
            dt = event(1, 0.0)
            turn = phi + dt
            r_min = b / advance(dt)[0]
            phis.append(turn)
            radii.append(r_min)
        if wn <= 0 and vn < 0:
            if turn is None or b <= critical:
                raise RuntimeError("unresolved critical ray, increase steps")
            end = phi + event(0, 0.0)
            # The two asymptotes are symmetric about periapsis, regardless
            # of where the incoming segment was truncated for display.
            deflection = 2 * (end - turn) - math.pi
            phis.append(end)
            radii.append(math.inf)
            return False, r_min, deflection, np.asarray(phis), np.asarray(radii)
        w, v = wn, vn
        phis.append((i + 1) * h)
        radii.append(b / w)
    raise RuntimeError("ray still in flight, increase max_phi and steps together")


def novikov_thorne_temperature(
    r: np.ndarray,
    r_isco: float,
    peak_temp_k: float,
) -> np.ndarray:
    """Novikov-Thorne radial temperature profile T(r) ~ r^(-3/4) * (1 - sqrt(r_isco / r))^(1/4).

    Normalized so the maximum temperature equals peak_temp_k (attained near r = (49/36) r_isco).
    """
    r_arr = np.asarray(r, dtype=np.float64)
    r_safe = np.maximum(r_arr, r_isco + 1e-6)
    f = (r_safe ** -0.75) * np.maximum(0.0, 1.0 - np.sqrt(r_isco / r_safe)) ** 0.25
    # Exact peak of r^(-3/4) * (1 - sqrt(r_isco/r))^(1/4) occurs at r_peak = (49/36) * r_isco
    r_peak = (49.0 / 36.0) * r_isco
    f_peak = (r_peak ** -0.75) * ((1.0 - math.sqrt(r_isco / r_peak)) ** 0.25)
    t_out = np.where(r_arr > r_isco, peak_temp_k * (f / max(f_peak, 1e-12)), 0.0)
    return t_out


def blackbody_rgb(temp_k: np.ndarray) -> np.ndarray:
    """Vectorized Planckian blackbody RGB color approximation (1,000 K to 40,000 K).

    Returns array of shape (..., 3) with linear-ish RGB values in [0, 1].
    """
    t = np.clip(np.asarray(temp_k, dtype=np.float64), 900.0, 40000.0) / 100.0

    # Red channel
    r = np.where(
        t <= 66.0,
        1.0,
        np.clip(1.292936186 * np.maximum(t - 60.0, 1e-3) ** -0.1332047592, 0.0, 1.0),
    )

    # Green channel
    g_low = np.clip(0.390081579 * np.log(np.maximum(t, 1.0)) - 0.631841444, 0.0, 1.0)
    g_high = np.clip(1.129890861 * np.maximum(t - 60.0, 1e-3) ** -0.0755148492, 0.0, 1.0)
    g = np.where(t <= 66.0, g_low, g_high)

    # Blue channel
    b_mid = np.clip(0.543206789 * np.log(np.maximum(t - 10.0, 1.0)) - 1.196254089, 0.0, 1.0)
    b = np.where(t >= 66.0, 1.0, np.where(t <= 19.0, 0.0, b_mid))

    # Deepen cool plasma (< 3800 K) toward fiery crimson-amber & boost hot (> 9500 K) sapphire-blue
    cool = np.clip((t - 9.0) / 16.0, 0.0, 1.0)
    r = r * (0.55 + 0.45 * cool)
    g = g * (0.20 + 0.68 * cool)
    b = np.where(t < 58.0, b * 0.62, b)
    # Hot relativistic blueshift (> 9500 K) glows electric blue-white
    hot = np.clip((t - 85.0) / 70.0, 0.0, 1.0)
    r = r * (1.0 - 0.28 * hot)
    g = g * (1.0 - 0.08 * hot)

    return np.stack([r, g, b], axis=-1)


def _disk_turbulence(r: np.ndarray, phi: np.ndarray, r_in: float, r_out: float, phase: float) -> np.ndarray:
    """Multi-octave logarithmic spiral plasma filaments (MRI-inspired accretion texture)."""
    log_r = np.log(np.maximum(r / max(r_in, 0.5), 1.0))
    # Sheared spiral arms + concentric magneto-rotational rings
    arm1 = np.sin(2.0 * phi - 7.5 * log_r + phase)
    arm2 = np.sin(3.0 * phi - 13.0 * log_r - 1.4 * phase)
    arm3 = np.sin(5.0 * phi - 21.0 * log_r + 2.1 * phase)
    rings = np.cos(18.0 * log_r + 0.6 * np.sin(3.0 * phi + phase))
    fine = np.sin(9.0 * phi - 34.0 * log_r + 0.8 * phase)

    turb = 0.58 + 0.20 * arm1 + 0.13 * arm2 + 0.08 * arm3 + 0.12 * rings + 0.05 * fine
    # Smooth outer taper so disk edge dissolves organically into space
    outer_fade = np.clip((r_out - r) / max(0.28 * r_out, 1.0), 0.0, 1.0)
    outer_fade = outer_fade * outer_fade * (3.0 - 2.0 * outer_fade)
    return np.clip(turb, 0.15, 1.35) * outer_fade


def _sample_celestial_background(
    vx: np.ndarray,
    vy: np.ndarray,
    vz: np.ndarray,
    cfg: SpacetimeConfig,
    cam_forward: np.ndarray,
) -> np.ndarray:
    """Sample procedural deep-space starfield, subtle nebula, and lensed spiral galaxy."""
    n = vx.shape[0]
    rgb = np.zeros((n, 3), dtype=np.float64)

    # Normalize asymptotic direction
    vnorm = np.sqrt(vx * vx + vy * vy + vz * vz) + 1e-12
    dx = vx / vnorm
    dy = vy / vnorm
    dz = vz / vnorm

    # Spherical coordinates
    theta = np.arccos(np.clip(dz, -1.0, 1.0))  # [0, pi]
    phi = np.arctan2(dy, dx)  # [-pi, pi]

    # Subtle tilted galactic dust / nebula band
    gal_lat = 0.35 * dx - 0.25 * dy + 0.90 * dz
    band = np.exp(-((gal_lat / 0.22) ** 2))
    dust = 0.5 + 0.5 * np.sin(3.0 * phi + 2.2 * theta) * np.cos(5.0 * phi - 1.7 * theta)
    nebula_scale = 0.045 * cfg.star_density
    rgb[:, 0] += nebula_scale * band * (0.45 + 0.55 * dust)
    rgb[:, 1] += nebula_scale * band * (0.55 + 0.45 * dust)
    rgb[:, 2] += nebula_scale * band * (0.85 + 0.35 * dust)

    # Multi-layer procedural starfield on cubed-sphere / equirectangular grid
    if cfg.star_density > 0.0:
        for grid_n, threshold, gain in ((190.0, 0.986, 1.15), (340.0, 0.992, 0.72)):
            u_g = (phi + math.pi) / (2.0 * math.pi) * grid_n
            v_g = theta / math.pi * (grid_n * 0.5)
            iu = np.floor(u_g)
            iv = np.floor(v_g)
            fu = u_g - iu - 0.5
            fv = v_g - iv - 0.5

            # Deterministic hash per cell
            h1 = np.sin(iu * 127.1 + iv * 311.7) * 43758.5453123
            h1 = h1 - np.floor(h1)
            h2 = np.sin(iu * 269.5 + iv * 183.3) * 43758.5453123
            h2 = h2 - np.floor(h2)
            h3 = np.sin(iu * 419.2 + iv * 371.9) * 43758.5453123
            h3 = h3 - np.floor(h3)

            # Star offset inside cell
            ox = (h2 - 0.5) * 0.55
            oy = (h3 - 0.5) * 0.55
            dist2 = (fu - ox) ** 2 + (fv - oy) ** 2

            # Effective threshold modulated by star_density
            eff_thresh = 1.0 - (1.0 - threshold) * cfg.star_density
            is_star = h1 > eff_thresh
            if np.any(is_star):
                mag = np.where(is_star, (np.maximum(h1 - eff_thresh, 0.0) / max(1.0 - eff_thresh, 1e-6)) ** 1.6, 0.0)
                star_val = gain * mag * np.exp(-dist2 / 0.018)
                # Stellar color diversity (blue-white O/B, solar white, warm K/M)
                star_temp = 3400.0 + 11500.0 * (h2 ** 1.4)
                star_col = blackbody_rgb(star_temp)
                rgb += star_val[:, None] * star_col

    # Aligned background spiral galaxy (produces true Einstein ring when galaxy_alignment ~= 0)
    if cfg.galaxy_enabled and cfg.galaxy_brightness > 0.0:
        # Place galaxy directly behind the black hole along cam_forward, offset by galaxy_alignment
        up_ref = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        if abs(float(np.dot(cam_forward, up_ref))) > 0.95:
            up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        g_right = np.cross(cam_forward, up_ref)
        g_right /= np.linalg.norm(g_right)
        g_up = np.cross(g_right, cam_forward)

        off = float(cfg.galaxy_alignment)
        g_dir = cam_forward + off * (0.75 * g_right + 0.35 * g_up)
        g_dir /= np.linalg.norm(g_dir)

        # Tangent plane coordinates around g_dir
        cos_ang = dx * g_dir[0] + dy * g_dir[1] + dz * g_dir[2]
        front = cos_ang > 0.85
        if np.any(front):
            gx = dx * g_right[0] + dy * g_right[1] + dz * g_right[2] - off * 0.75
            gy = dx * g_up[0] + dy * g_up[1] + dz * g_up[2] - off * 0.35
            # Slight elliptical tilt for spiral galaxy aesthetics
            gx_t = gx
            gy_t = gy * 1.35
            gr = np.sqrt(gx_t * gx_t + gy_t * gy_t)
            gphi = np.arctan2(gy_t, gx_t)

            # Luminous core + 2-arm blue spiral disk
            core = np.exp(-((gr / 0.022) ** 2))
            spiral = np.exp(-((gr / 0.095) ** 1.5)) * (
                0.55 + 0.45 * np.cos(2.0 * gphi - 18.0 * gr)
            )
            clumps = 0.75 + 0.25 * np.sin(5.0 * gphi - 32.0 * gr)
            mask = front.astype(np.float64)
            gb = cfg.galaxy_brightness * mask

            # Warm golden core + electric sapphire-cyan spiral arms
            rgb[:, 0] += gb * (1.25 * core + 0.35 * spiral * clumps)
            rgb[:, 1] += gb * (1.05 * core + 0.68 * spiral * clumps)
            rgb[:, 2] += gb * (0.85 * core + 1.35 * spiral * clumps)

    return rgb


def _gaussian_blur_rgb(img: np.ndarray, sigma: float) -> np.ndarray:
    """Fast separable 1D Gaussian blur in pure NumPy (zero SciPy dependency)."""
    if sigma <= 0.2:
        return img.copy()
    radius = max(1, int(math.ceil(3.0 * sigma)))
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= kernel.sum()

    h, w, _ = img.shape
    # Keep the weighted taps in cache. Each output row reads its neighbors
    # from the full horizontal result. Only the real image boundary is padded.
    rows = max(1, 32_768 // w)
    tmp = np.zeros_like(img)
    for start in range(0, h, rows):
        band = tmp[start : start + rows]
        source = np.pad(img[start : start + rows], ((0, 0), (radius, radius), (0, 0)), mode="edge")
        for k, weight in enumerate(kernel):
            band += weight * source[:, k : k + w]

    out = np.zeros_like(img)
    for start in range(0, h, rows):
        band = out[start : start + rows]
        top = start - radius
        bottom = start + len(band) + radius
        source = tmp[max(0, top) : bottom]
        if top < 0 or bottom > h:
            border = (max(0, -top), max(0, bottom - h))
            source = np.pad(source, (border, (0, 0), (0, 0)), mode="edge")
        for k, weight in enumerate(kernel):
            band += weight * source[k : k + len(band)]
    return out


def _eht_radio_colormap(intensity: np.ndarray) -> np.ndarray:
    """Event Horizon Telescope 230 GHz brightness temperature false-color map (black -> crimson -> orange -> gold -> white)."""
    x = np.clip(intensity, 0.0, 1.0)
    r = np.clip(1.65 * x ** 0.72, 0.0, 1.0)
    g = np.clip(1.35 * np.maximum(0.0, x - 0.14) ** 1.05, 0.0, 1.0)
    b = np.clip(1.60 * np.maximum(0.0, x - 0.52) ** 1.35, 0.0, 1.0)
    return np.stack([r, g, b], axis=-1)


def _aces_tonemap(hdr: np.ndarray) -> np.ndarray:
    """ACES filmic tone mapping (Narkowicz 2015 fit) + sRGB gamma."""
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    mapped = np.clip((hdr * (a * hdr + b)) / (hdr * (c * hdr + d) + e), 0.0, 1.0)
    return mapped ** (1.0 / 2.2)


# Bound the RK4 working arrays independently of output resolution. The final
# image and optical effects still need space proportional to the full canvas.
_RAYS_PER_BATCH = 8_192
_SINGLE_BATCH_LIMIT = 65_536


@dataclass(frozen=True)
class _RayBatch:
    hdr: np.ndarray
    captured: int
    escaped: int
    opaque: int
    unresolved: int
    photon_ring: int


def _trace_batch(
    cfg: SpacetimeConfig,
    u_flat: np.ndarray,
    v_flat: np.ndarray,
    r_escape: float,
    budget: int,
) -> _RayBatch:
    """Integrate independent rays at the supplied full-image pixel centers."""
    n_pix = u_flat.size
    a_spin = cfg.spin
    r_s = SCHWARZSCHILD_RADIUS
    r_plus = kerr_horizon_radius(a_spin)
    r_isco = kerr_isco_radius(a_spin)
    r_ph = kerr_photon_orbit_radius(a_spin)
    r_out = max(cfg.disk_outer_m, r_isco + 3.0)

    is_binary = cfg.binary_separation_m > 0.0
    if is_binary:
        q = max(0.15, min(1.0, float(cfg.binary_mass_ratio)))
        m1 = 1.0 / (1.0 + q)
        m2 = q / (1.0 + q)
        rs1 = 2.0 * m1
        rs2 = 2.0 * m2
        sep = float(cfg.binary_separation_m)
        c1x = -m2 * sep
        c2x = m1 * sep
    else:
        m1 = 1.0
        m2 = 0.0
        rs1 = r_s
        rs2 = 0.0
        c1x = 0.0
        c2x = 0.0

    # Camera setup in 3D Cartesian coordinates
    inc = math.radians(cfg.inclination_deg)
    az = math.radians(float(cfg.azimuth_deg))
    cam_dist = float(cfg.distance_rs) * r_s
    cam_pos = np.array(
        [
            cam_dist * math.sin(inc) * math.cos(az),
            cam_dist * math.sin(inc) * math.sin(az),
            cam_dist * math.cos(inc),
        ],
        dtype=np.float64,
    )
    cam_forward = -cam_pos / np.linalg.norm(cam_pos)
    # Tangent to the azimuthal circle, including the limit at either pole.
    cam_right = np.array([-math.sin(az), math.cos(az), 0.0], dtype=np.float64)
    cam_up = np.cross(cam_right, cam_forward)

    # Initial ray positions and unit velocities
    vx = cam_forward[0] + u_flat * cam_right[0] + v_flat * cam_up[0]
    vy = cam_forward[1] + u_flat * cam_right[1] + v_flat * cam_up[1]
    vz = cam_forward[2] + u_flat * cam_right[2] + v_flat * cam_up[2]
    vnorm = np.sqrt(vx * vx + vy * vy + vz * vz)
    vx /= vnorm
    vy /= vnorm
    vz /= vnorm

    px = np.full(n_pix, cam_pos[0], dtype=np.float64)
    py = np.full(n_pix, cam_pos[1], dtype=np.float64)
    pz = np.full(n_pix, cam_pos[2], dtype=np.float64)

    # Precompute constant Kerr effective gravitational radius per ray from initial physical L_z
    # Physical photon travels from disk -> camera (-v), so L_z,phys = -(r x v)_z
    lx0 = py * vz - pz * vy
    ly0 = pz * vx - px * vz
    lz0 = px * vy - py * vx
    l_mag0 = np.sqrt(lx0 * lx0 + ly0 * ly0 + lz0 * lz0) + 1e-12
    s_prograde = np.clip(-lz0 / l_mag0, -1.0, 1.0)

    if is_binary:
        r_eff_all = np.full(n_pix, r_s, dtype=np.float64)
        r_cap_all = np.full(n_pix, r_s, dtype=np.float64)
    else:
        # Exact Schwarzschild at a*=0; authentic D-shaped asymmetric Kerr shadow for a*>0
        r_eff_all = r_s * (1.0 - 0.36 * a_spin * s_prograde - 0.04 * a_spin * a_spin)
        r_cap_all = np.maximum(r_plus, 0.52 * r_eff_all)

    # Radiative accumulation buffers
    acc_r = np.zeros(n_pix, dtype=np.float64)
    acc_g = np.zeros(n_pix, dtype=np.float64)
    acc_b = np.zeros(n_pix, dtype=np.float64)
    trans = np.ones(n_pix, dtype=np.float64)
    captured = np.zeros(n_pix, dtype=bool)
    min_r_seen = np.full(n_pix, cam_dist, dtype=np.float64)
    crossings = np.zeros(n_pix, dtype=np.int32)
    final_vx = vx.copy()
    final_vy = vy.copy()
    final_vz = vz.copy()

    # Active index compaction for high CPU throughput
    idx = np.arange(n_pix, dtype=np.int32)
    r_escape2 = r_escape * r_escape

    def accel_single(
        x: np.ndarray,
        y: np.ndarray,
        z: np.ndarray,
        ux: np.ndarray,
        uy: np.ndarray,
        uz: np.ndarray,
        r_eff: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        r2 = x * x + y * y + z * z + 1e-9
        lx = y * uz - z * uy
        ly = z * ux - x * uz
        lz = x * uy - y * ux
        l2 = lx * lx + ly * ly + lz * lz
        inv_r5 = 1.0 / (r2 * r2 * np.sqrt(r2))
        coeff = -1.5 * r_eff * l2 * inv_r5
        ax = coeff * x
        ay = coeff * y
        az_a = coeff * z
        if a_spin > 0.0:
            # Subtle gravitomagnetic frame-dragging twist near ergosphere
            lt = 0.85 * a_spin * inv_r5
            ax = ax + lt * uy
            ay = ay - lt * ux
        return ax, ay, az_a

    def accel_binary(
        x: np.ndarray,
        y: np.ndarray,
        z: np.ndarray,
        ux: np.ndarray,
        uy: np.ndarray,
        uz: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        # Mass 1 at (c1x, 0, 0)
        x1 = x - c1x
        r1_2 = x1 * x1 + y * y + z * z + 1e-9
        l1x = y * uz - z * uy
        l1y = z * ux - x1 * uz
        l1z = x1 * uy - y * ux
        l1_2 = l1x * l1x + l1y * l1y + l1z * l1z
        c1 = -1.5 * rs1 * l1_2 / (r1_2 * r1_2 * np.sqrt(r1_2))

        # Mass 2 at (c2x, 0, 0)
        x2 = x - c2x
        r2_2 = x2 * x2 + y * y + z * z + 1e-9
        l2x = y * uz - z * uy
        l2y = z * ux - x2 * uz
        l2z = x2 * uy - y * ux
        l2_2 = l2x * l2x + l2y * l2y + l2z * l2z
        c2 = -1.5 * rs2 * l2_2 / (r2_2 * r2_2 * np.sqrt(r2_2))

        return c1 * x1 + c2 * x2, (c1 + c2) * y, (c1 + c2) * z

    # Working arrays for active rays
    x = px
    y = py
    z = pz
    ux = vx
    uy = vy
    uz = vz
    r_eff = r_eff_all
    r_cap = r_cap_all

    escaped_mask = np.zeros(n_pix, dtype=bool)
    opaque_count = 0
    for _step in range(budget):
        if idx.size == 0:
            break

        if is_binary:
            r1 = np.sqrt((x - c1x) ** 2 + y * y + z * z)
            r2 = np.sqrt((x - c2x) ** 2 + y * y + z * z)
            r_near = np.minimum(r1, r2)
        else:
            r_near = np.sqrt(x * x + y * y + z * z)

        min_r_seen[idx] = np.minimum(min_r_seen[idx], r_near)

        # Adaptive step size: tiny near photon sphere, large in weak field
        h = np.clip(0.085 * r_near, 0.045, 0.65)
        h_half = 0.5 * h

        # RK4 integration step
        if is_binary:
            k1_ax, k1_ay, k1_az = accel_binary(x, y, z, ux, uy, uz)
            k2_ux, k2_uy, k2_uz = ux + h_half * k1_ax, uy + h_half * k1_ay, uz + h_half * k1_az
            k2_ax, k2_ay, k2_az = accel_binary(
                x + h_half * ux, y + h_half * uy, z + h_half * uz, k2_ux, k2_uy, k2_uz
            )
            k3_ux, k3_uy, k3_uz = ux + h_half * k2_ax, uy + h_half * k2_ay, uz + h_half * k2_az
            k3_ax, k3_ay, k3_az = accel_binary(
                x + h_half * k2_ux, y + h_half * k2_uy, z + h_half * k2_uz, k3_ux, k3_uy, k3_uz
            )
            k4_ux, k4_uy, k4_uz = ux + h * k3_ax, uy + h * k3_ay, uz + h * k3_az
            k4_ax, k4_ay, k4_az = accel_binary(
                x + h * k3_ux, y + h * k3_uy, z + h * k3_uz, k4_ux, k4_uy, k4_uz
            )
        else:
            k1_ax, k1_ay, k1_az = accel_single(x, y, z, ux, uy, uz, r_eff)
            k2_ux, k2_uy, k2_uz = ux + h_half * k1_ax, uy + h_half * k1_ay, uz + h_half * k1_az
            k2_ax, k2_ay, k2_az = accel_single(
                x + h_half * ux, y + h_half * uy, z + h_half * uz, k2_ux, k2_uy, k2_uz, r_eff
            )
            k3_ux, k3_uy, k3_uz = ux + h_half * k2_ax, uy + h_half * k2_ay, uz + h_half * k2_az
            k3_ax, k3_ay, k3_az = accel_single(
                x + h_half * k2_ux, y + h_half * k2_uy, z + h_half * k2_uz, k3_ux, k3_uy, k3_uz, r_eff
            )
            k4_ux, k4_uy, k4_uz = ux + h * k3_ax, uy + h * k3_ay, uz + h * k3_az
            k4_ax, k4_ay, k4_az = accel_single(
                x + h * k3_ux, y + h * k3_uy, z + h * k3_uz, k4_ux, k4_uy, k4_uz, r_eff
            )

        x_new = x + (h / 6.0) * (ux + 2.0 * k2_ux + 2.0 * k3_ux + k4_ux)
        y_new = y + (h / 6.0) * (uy + 2.0 * k2_uy + 2.0 * k3_uy + k4_uy)
        z_new = z + (h / 6.0) * (uz + 2.0 * k2_uz + 2.0 * k3_uz + k4_uz)

        ux_new = ux + (h / 6.0) * (k1_ax + 2.0 * k2_ax + 2.0 * k3_ax + k4_ax)
        uy_new = uy + (h / 6.0) * (k1_ay + 2.0 * k2_ay + 2.0 * k3_ay + k4_ay)
        uz_new = uz + (h / 6.0) * (k1_az + 2.0 * k2_az + 2.0 * k3_az + k4_az)

        # Relativistic polar jet volumetric glow (for polar-quasar)
        if cfg.jet_strength > 0.0:
            rho_cyl = np.sqrt(x_new * x_new + y_new * y_new)
            z_abs = np.abs(z_new)
            jet_w = 0.45 + 0.16 * z_abs
            in_jet = (z_abs > r_plus * 1.05) & (z_abs < 18.0) & (rho_cyl < jet_w * 2.5)
            if np.any(in_jet):
                ji = idx[in_jet]
                jr = rho_cyl[in_jet]
                jz = z_abs[in_jet]
                jw = jet_w[in_jet]
                jh = h[in_jet]
                emit = (
                    cfg.jet_strength
                    * 0.045
                    * jh
                    * np.exp(-((jr / jw) ** 2))
                    * np.exp(-jz / 7.5)
                )
                tr = trans[ji]
                acc_r[ji] += tr * emit * 0.52
                acc_g[ji] += tr * emit * 0.78
                acc_b[ji] += tr * emit * 1.35

        # Equatorial accretion disk plane crossing (z = 0)
        if cfg.disk_enabled:
            crossed = (z * z_new) <= 0.0
            if np.any(crossed):
                denom = z[crossed] - z_new[crossed]
                frac = np.where(np.abs(denom) > 1e-12, z[crossed] / denom, 0.5)
                frac = np.clip(frac, 0.0, 1.0)
                xc = x[crossed] + frac * (x_new[crossed] - x[crossed])
                yc = y[crossed] + frac * (y_new[crossed] - y[crossed])
                rc = np.sqrt(xc * xc + yc * yc)

                if is_binary:
                    r_to_1 = np.sqrt((xc - c1x) ** 2 + yc * yc)
                    r_to_2 = np.sqrt((xc - c2x) ** 2 + yc * yc)
                    # Circumbinary disk + luminous tidal bridge between the two BHs
                    in_cb = (rc >= 4.2) & (rc <= r_out)
                    in_bridge = (
                        (xc >= c1x - 0.8)
                        & (xc <= c2x + 0.8)
                        & (np.abs(yc) < 1.35)
                        & (r_to_1 > rs1 * 1.12)
                        & (r_to_2 > rs2 * 1.12)
                    )
                    in_disk = in_cb | in_bridge
                else:
                    # Include soft plunging-region tail down to 0.88 * r_isco
                    r_inner_vis = max(r_plus * 1.04, r_isco * 0.92)
                    in_disk = (rc >= r_inner_vis) & (rc <= r_out)

                if np.any(in_disk):
                    hit_local = np.nonzero(crossed)[0][in_disk]
                    hit_pix = idx[hit_local]
                    r_hit = rc[in_disk]
                    x_hit = xc[in_disk]
                    y_hit = yc[in_disk]
                    phi_hit = np.arctan2(y_hit, x_hit)

                    # Novikov-Thorne radial temperature profile
                    r_nt_in = 3.6 if is_binary else r_isco
                    t_emit = novikov_thorne_temperature(
                        np.maximum(r_hit, r_nt_in * 1.015), r_nt_in, cfg.disk_temp_k
                    )
                    # Soft inner edge ramp so the ISCO boundary looks smooth and physical
                    if not is_binary:
                        inner_ramp = np.clip((r_hit - r_plus) / max(r_isco - r_plus, 0.35), 0.0, 1.0)
                        t_emit = np.maximum(t_emit, cfg.disk_temp_k * 0.35 * inner_ramp)

                    # Relativistic Keplerian Doppler beaming + gravitational redshift
                    if cfg.doppler_beaming:
                        # Prograde counter-clockwise orbital velocity in Kerr
                        omega_k = 1.0 / (r_hit ** 1.5 + a_spin)
                        g_grav = np.sqrt(np.maximum(1.0 - r_s / np.maximum(r_hit, r_s * 1.03), 0.06))
                        beta = np.clip(r_hit * omega_k / g_grav, 0.0, 0.68)
                        gamma = 1.0 / np.sqrt(1.0 - beta * beta)

                        # Disk tangent vector (-sin phi, cos phi, 0)
                        tx = -np.sin(phi_hit)
                        ty = np.cos(phi_hit)

                        # Photon direction toward observer is -u_ray
                        u_norm = np.sqrt(
                            ux_new[hit_local] ** 2 + uy_new[hit_local] ** 2 + uz_new[hit_local] ** 2
                        ) + 1e-12
                        kx = -ux_new[hit_local] / u_norm
                        ky = -uy_new[hit_local] / u_norm

                        cos_alpha = tx * kx + ty * ky
                        g_doppler = 1.0 / (gamma * (1.0 - beta * cos_alpha))
                        g_total = np.clip(g_grav * g_doppler, 0.25, 2.35)
                    else:
                        g_grav = np.sqrt(np.maximum(1.0 - r_s / np.maximum(r_hit, r_s * 1.03), 0.08))
                        g_total = g_grav

                    t_obs = t_emit * g_total
                    col = blackbody_rgb(t_obs)
                    turb = _disk_turbulence(r_hit, phi_hit, r_nt_in, r_out, cfg.disk_phase)

                    if is_binary:
                        # Boost tidal bridge brightness between the two horizons
                        bridge_mask = (
                            (x_hit >= c1x - 0.8) & (x_hit <= c2x + 0.8) & (np.abs(y_hit) < 1.35)
                        )
                        bridge_boost = np.where(
                            bridge_mask,
                            1.35 * np.exp(-((y_hit / 0.72) ** 2)),
                            0.0,
                        )
                        turb = np.maximum(turb, bridge_boost)

                    # Relativistic specific intensity I_obs = g^4 * I_emit
                    # Use gentle exponent on T_emit for wide dynamic range visibility
                    radial_flux = (t_emit / max(cfg.disk_temp_k, 1000.0)) ** 2.2
                    # Secondary / photon-ring crossings (crossings >= 1) get crisp relativistic ring glow
                    prev_cross = crossings[hit_pix]
                    ring_boost = np.where(prev_cross >= 1, 1.35, 1.0)
                    intensity = cfg.disk_brightness * radial_flux * (g_total ** 4) * turb * ring_boost

                    # Semi-transparent plasma so primary, secondary, and photon ring all shine
                    alpha = np.clip(0.55 + 0.38 * radial_flux * turb, 0.15, 0.92)
                    weight = trans[hit_pix] * alpha
                    acc_r[hit_pix] += weight * intensity * col[:, 0]
                    acc_g[hit_pix] += weight * intensity * col[:, 1]
                    acc_b[hit_pix] += weight * intensity * col[:, 2]
                    trans[hit_pix] *= 1.0 - alpha * 0.72
                    crossings[hit_pix] += 1

        # Check capture & escape
        if is_binary:
            r1_new = np.sqrt((x_new - c1x) ** 2 + y_new * y_new + z_new * z_new)
            r2_new = np.sqrt((x_new - c2x) ** 2 + y_new * y_new + z_new * z_new)
            hit_bh = (r1_new <= rs1 * 1.02) | (r2_new <= rs2 * 1.02)
            r_new2 = x_new * x_new + y_new * y_new + z_new * z_new
        else:
            r_new2 = x_new * x_new + y_new * y_new + z_new * z_new
            hit_bh = r_new2 <= (r_cap * r_cap)

        escaped = (r_new2 > r_escape2) & ~hit_bh
        opaque = (trans[idx] < 0.015) & ~hit_bh & ~escaped
        opaque_count += int(np.count_nonzero(opaque))

        if np.any(hit_bh):
            captured[idx[hit_bh]] = True

        done = hit_bh | escaped | opaque
        if np.any(escaped):
            esc_pix = idx[escaped]
            escaped_mask[esc_pix] = True
            final_vx[esc_pix] = ux_new[escaped]
            final_vy[esc_pix] = uy_new[escaped]
            final_vz[esc_pix] = uz_new[escaped]

        keep = ~done
        if not np.all(keep):
            idx = idx[keep]
            x = x_new[keep]
            y = y_new[keep]
            z = z_new[keep]
            ux = ux_new[keep]
            uy = uy_new[keep]
            uz = uz_new[keep]
            r_eff = r_eff[keep]
            r_cap = r_cap[keep]
        else:
            x, y, z = x_new, y_new, z_new
            ux, uy, uz = ux_new, uy_new, uz_new

    # A budget-limited direction is not an asymptotic sky coordinate.
    # Keep any disk emission accumulated so far, with no invented background.
    bg_mask = escaped_mask
    if np.any(bg_mask):
        bg_rgb = _sample_celestial_background(
            final_vx[bg_mask], final_vy[bg_mask], final_vz[bg_mask], cfg, cam_forward
        )
        tr_bg = trans[bg_mask]
        acc_r[bg_mask] += tr_bg * bg_rgb[:, 0]
        acc_g[bg_mask] += tr_bg * bg_rgb[:, 1]
        acc_b[bg_mask] += tr_bg * bg_rgb[:, 2]

    # Razor-sharp relativistic photon ring shimmer for rays skimming r_ph
    if cfg.disk_enabled and not is_binary:
        near_ph = escaped_mask & (min_r_seen < r_ph * 1.16) & (crossings >= 1)
        if np.any(near_ph):
            # Narrow exponential ring right at the critical curve
            closeness = np.exp(-(((min_r_seen[near_ph] - r_ph) / (0.065 * r_ph)) ** 2))
            ring_col = blackbody_rgb(np.full(int(np.sum(near_ph)), cfg.disk_temp_k * 1.25))
            ring_amp = 0.55 * cfg.disk_brightness * closeness
            acc_r[near_ph] += ring_amp * ring_col[:, 0]
            acc_g[near_ph] += ring_amp * ring_col[:, 1]
            acc_b[near_ph] += ring_amp * ring_col[:, 2]

    return _RayBatch(
        hdr=np.stack([acc_r, acc_g, acc_b], axis=-1),
        captured=int(np.count_nonzero(captured)),
        escaped=int(np.count_nonzero(escaped_mask)),
        opaque=opaque_count,
        unresolved=int(idx.size),
        photon_ring=int(np.count_nonzero(escaped_mask & (crossings >= 2))),
    )


def trace_scene(
    cfg: SpacetimeConfig,
    width: int = 640,
    height: int = 360,
) -> tuple[np.ndarray, dict[str, float]]:
    """Vectorized pure-NumPy RK4 general-relativistic ray-tracer.

    Returns:
        rgb_u8: uint8 image array of shape (height, width, 3).
        stats: image diagnostics and mutually exclusive termination counts.
    """
    if width < 2 or height < 2:
        raise ValueError("render width and height must each be at least 2 pixels")
    cam_dist = float(cfg.distance_rs) * SCHWARZSCHILD_RADIUS
    r_escape = max(cam_dist * 1.45, 42.0)
    # A fixed step budget can expire before the far side of a distant view.
    # Reserve 128 extra steps for the adaptive region near the photon sphere.
    budget = cfg.max_steps or min(512, math.ceil((cam_dist + r_escape) / 0.65) + 128)
    # Pixel grid (image plane)
    aspect = float(width) / float(height)
    tan_half = math.tan(math.radians(float(cfg.fov_deg)) * 0.5)
    # The field of view spans the edges. Launch one ray per pixel center.
    u_lin = ((2 * np.arange(width) + 1) / width - 1) * aspect * tan_half
    v_lin = (1 - (2 * np.arange(height) + 1) / height) * tan_half
    n_pix = width * height
    hdr = np.empty((n_pix, 3), dtype=np.float64)
    captured_count = escaped_count = opaque_count = unresolved_count = photon_ring_hits = 0
    # Avoid repeatedly starting the integrator for a small preview.
    size = n_pix if n_pix <= _SINGLE_BATCH_LIMIT else _RAYS_PER_BATCH
    for start in range(0, n_pix, size):
        stop = min(start + size, n_pix)
        rows, cols = np.divmod(np.arange(start, stop), width)
        batch = _trace_batch(cfg, u_lin[cols], v_lin[rows], r_escape, budget)
        hdr[start:stop] = batch.hdr
        captured_count += batch.captured
        escaped_count += batch.escaped
        opaque_count += batch.opaque
        unresolved_count += batch.unresolved
        photon_ring_hits += batch.photon_ring

    # Keep the statistics, bloom and radio beam global across batch boundaries.
    hdr = hdr.reshape(height, width, 3)

    # Diagnostics before post-processing
    left_lum = float(np.mean(hdr[:, : width // 2, :]))
    right_lum = float(np.mean(hdr[:, (width + 1) // 2 :, :]))
    doppler_asym = (left_lum + 1e-9) / (right_lum + 1e-9)

    if cfg.radio_mode:
        # EHT 230 GHz VLBI interferometric beam convolution + false-color
        lum = 0.299 * hdr[:, :, 0] + 0.587 * hdr[:, :, 1] + 0.114 * hdr[:, :, 2]
        sigma = max(2.0, width / 95.0)
        blurred = _gaussian_blur_rgb(lum[:, :, None], sigma)[:, :, 0]
        # Dynamic range compression for VLBI brightness temperature
        p99 = float(np.percentile(blurred, 99.6)) + 1e-6
        norm_tb = np.clip(blurred / (p99 * 1.05), 0.0, 1.0)
        srgb = _eht_radio_colormap(norm_tb)
    else:
        # Cinematic multi-scale optical bloom + ACES filmic tone mapping
        if cfg.bloom_strength > 0.0:
            bright = np.maximum(hdr - 0.55, 0.0)
            bloom_tight = _gaussian_blur_rgb(bright, max(1.2, width / 220.0))
            bloom_wide = _gaussian_blur_rgb(bright, max(3.0, width / 65.0))
            bloom_tight *= 0.65
            bloom_tight += 0.45 * bloom_wide
            hdr += cfg.bloom_strength * bloom_tight
            del bright, bloom_tight, bloom_wide
        srgb = _aces_tonemap(hdr)

    rgb_u8 = np.clip(np.round(srgb * 255.0), 0, 255).astype(np.uint8)
    stats = {
        "step_budget": budget,
        "escaped_pixels": escaped_count,
        "captured_pixels": captured_count,
        "opaque_pixels": opaque_count,
        "unresolved_pixels": unresolved_count,
        "shadow_fraction": captured_count / n_pix,
        "doppler_asymmetry": doppler_asym,
        "left_mean_lum": left_lum,
        "right_mean_lum": right_lum,
        "photon_ring_pixels": float(photon_ring_hits),
        "r_isco": kerr_isco_radius(cfg.spin),
        "r_shadow": SCHWARZSCHILD_SHADOW_RADIUS * (1.0 - 0.038 * cfg.spin * cfg.spin),
    }
    return rgb_u8, stats
