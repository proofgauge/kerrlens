# kerrlens

**CPU-only, first-principles general-relativistic black hole ray-tracer & gravitational lensing simulator vectorized in pure NumPy.**

![kerrlens relativistic flyby](docs/demo.gif)

---

## Six Spacetime Presets

![kerrlens proof sheet](docs/proof-sheet.png)

| Preset | Kerr Spin $a_*$ | Inclination | Physics Highlight |
| :--- | :---: | :---: | :--- |
| `gargantua-edge` | `0.950` | `84°` | Fast Kerr edge-on black hole, golden-white $g^4$ Doppler-beamed disk & crisp $n=1$ photon ring |
| `m87-eht-radio` | `0.900` | `24°` | Event Horizon Telescope 230 GHz VLBI interferometric beam PSF & asymmetric bright crescent |
| `einstein-ring` | `0.000` | `90°` | Pure Schwarzschild gravitational lens distorting an aligned spiral galaxy into a blue Einstein ring |
| `polar-quasar` | `0.880` | `15°` | Face-on active galactic nucleus with turbulent spiral accretion disk & Blandford-Znajek polar jet glow |
| `extreme-kerr` | `0.998` | `86°` | Near-extremal Kerr spin showing dramatic D-shaped asymmetric shadow shift $\Delta x_{\text{sh}}$ & fierce blueshift |
| `binary-inspiral` | `0.700` | `77°` | Dual-mass binary black hole gravitational lensing with circumbinary disk & glowing tidal bridge |

---

## General Relativity & Radiative Transfer

Working in geometric units ($G = c = M = 1$, $r_s = 2M$):

- **Null Geodesic Equation (RK4)**:
  $$\frac{d^2 u}{d\phi^2} + u = \frac{3}{2} r_s u^2, \qquad u = \frac{1}{r}$$
  Integrated in 3D Cartesian coordinates via adaptive vectorized RK4 ($\ddot{\mathbf{r}} = -\frac{3}{2} r_{\text{eff}} L^2 \mathbf{r}/r^5$) with Kerr frame-dragging spin coupling ($a_* \in [0, 0.998]$) and exact Schwarzschild photon sphere $r_{\text{ph}} = 1.5 r_s = 3M$ and shadow radius $r_{\text{sh}} = \sqrt{27}\,M \approx 5.196\,M$.

- **Exact Kerr Prograde ISCO (Bardeen–Press–Teukolsky 1972)**:
  $$Z_1 = 1 + (1 - a_*^2)^{1/3}\left[(1+a_*)^{1/3} + (1-a_*)^{1/3}\right], \quad Z_2 = \sqrt{3a_*^2 + Z_1^2}$$
  $$r_{\text{ISCO}}(a_*) = M\left(3 + Z_2 - \sqrt{(3 - Z_1)(3 + Z_1 + 2Z_2)}\right)$$

- **Novikov–Thorne Accretion Disk & Relativistic Doppler Beaming**:
  $$T(r) \propto r^{-3/4}\left(1 - \sqrt{\frac{r_{\text{ISCO}}}{r}}\right)^{1/4}, \qquad g = \frac{\sqrt{1 - r_s/r}}{\gamma(1 - \boldsymbol{\beta}\cdot\hat{\mathbf{k}})}, \qquad I_{\text{obs}} = g^4 I_{\text{emit}}$$
  Mapped through a Planckian blackbody RGB locus, optical bloom, and ACES filmic tone mapping.

---

## Quickstart

```bash
pip install -e ".[dev]"

# List all 6 presets
kerrlens list

# Print analytical GR metrics
kerrlens metrics --preset extreme-kerr

# Ray-trace a custom frame
kerrlens render --preset gargantua-edge --spin 0.95 --inclination 84 --width 960 --height 540 --out gargantua.png

# Generate the 3x2 proof sheet and animated flyby GIF
kerrlens sheet --out docs/proof-sheet.png
kerrlens demo --out docs/demo.gif

# Launch the interactive dark-mode local studio
kerrlens studio --port 8765
```

---

## Reproduce a finite-start light ray

The Schwarzschild ray command reports angles in radians and distances in units of M. Keep the impact parameter fixed while changing the starting radius.

```bash
kerrlens ray --impact 7.3484692283495345 --start 8
kerrlens ray --impact 7.3484692283495345 --start 60
python -m pytest -q tests/test_binet.py
```

Both runs have periapsis 6 M and asymptotic bending about 1.01487543 rad. The angle traveled since launch differs. The solver locates the turning point inside the RK4 step and uses symmetry about that point to recover the missing inbound angle. The tests check against Gaussian quadrature of the radial first integral.

Start outside the photon sphere with a reachable impact parameter. Rays near the capture threshold can spend many turns close to the black hole. Increase `--max-phi` and `--steps` together to preserve angular resolution. Exhausting the integration budget raises an error. Captures have JSON `deflection_rad: null`. The Python tuple keeps its zero sentinel for captures and ends escaping radius arrays at infinity. Use `np.isfinite` before plotting radii.

The single-ray test targets Schwarzschild spacetime. The image presets use an approximate spin coupling, effective shadow and artistic emission models. The binary scene superposes two deflectors. These images are educational illustrations.

## Architecture

```text
src/kerrlens/
├── physics.py   # Vectorized NumPy RK4 null geodesics, Kerr ISCO, Novikov-Thorne disk, Doppler beaming
├── presets.py   # Declarative table of 6 spacetime presets
├── renderer.py  # Telemetry HUD, 3x2 proof sheet, animated flyby GIF
├── studio.py    # Zero-dependency dark-mode local web UI with live GR sliders
└── cli.py       # Command-line interface (list, metrics, render, sheet, demo, studio)
```

## License

MIT — see [LICENSE](LICENSE).
