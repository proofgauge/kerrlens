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
| `polar-quasar` | `0.880` | `18°` | Face-on active galactic nucleus with turbulent spiral accretion disk & Blandford-Znajek polar jet glow |
| `extreme-kerr` | `0.998` | `86°` | Near-extremal Kerr spin showing dramatic D-shaped asymmetric shadow shift $\Delta x_{\text{sh}}$ & fierce blueshift |
| `binary-inspiral` | `0.700` | `74°` | Dual-mass binary black hole gravitational lensing with circumbinary disk & glowing tidal bridge |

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

## Label a classroom illustration

Use a small still to compare the settings in Studio with the saved diagram.

```sh
kerrlens render --preset einstein-ring --spin 0.8 --width 320 --height 180 --out ring.png
kerrlens render --preset gargantua-edge --no-doppler --width 320 --height 180 --out disk.png
```

The first image uses a Kerr lens at spin 0.800. The second retains the
disk with Doppler beaming off. **Pure Lens** denotes a scene with no disk.
Studio flags controls that have no effect on a diskless view. The L/R
reading compares mean brightness in the left and right halves before
post-processing. Several scene features can affect that ratio.

When a changed setting would contradict a preset caption, the built-in
heading describes the current view. Python callers can still pass their
own `title` and `subtitle` to `render_frame`. Narrow frames use fewer
complete readings, omit subtitles that do not fit and shorten long titles
with an ellipsis. For a clean image, use `--no-hud` or `show_hud=False`.
The overlay does not change the traced resolution or the ray statistics.

Use `.png` for frames and sheets and `.gif` for flybys. Extensionless
filenames remain supported. A conflicting extension or a symbolic link at
the final output name is rejected before tracing. The encoder writes
beside the destination, checks for intervening changes and replaces the
previous regular file only after a successful save. Leave room for both
files and avoid concurrent writers.

Run `python -m pytest -q tests/test_illustration_exports.py` for the
label, thumbnail and file protection checks.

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

## Check convergence of a rendered view

```bash
kerrlens render --preset einstein-ring --distance 40 --width 96 --height 54 --no-hud --out ring.png
python -m pytest -W error tests/test_ray_budget.py
```

The renderer launches one ray per pixel center. It reports the step budget
and the number of unresolved rays. The example resolves all 5,184 rays
with the automatic budget of 430 steps. Reducing it to `--max-steps 210`
leaves 5,116 open paths. An unfinished ray keeps accumulated disk light
but receives no sky contribution. Increase the budget before interpreting
dark pixels. The automatic budget accounts for distance to the escape
sphere, allows 128 extra adaptive steps and caps work at 512 steps per ray.
Use `--max-steps` to override it.

### Rays and memory

Frames of up to 65,536 pixels use a single pass. Larger frames integrate
8,192 rays at a time. Pixel centers still use full-image coordinates.
The renderer combines the linear image before computing brightness,
optical bloom or the radio beam. The full image and those filters still
require memory proportional to the output dimensions.

The Einstein ring example below used Linux x86-64, Python 3.12 and NumPy
2.5.5 with one logical CPU. These are single observations per revision and
size. Background load can change timings. The earlier revision was
`817080c6b`. The RGB arrays and all returned diagnostics matched at both sizes.

| Resolution | Earlier peak RSS | Peak RSS | Earlier CPU time | CPU time |
| --- | ---: | ---: | ---: | ---: |
| 1280 × 720 | 569 MiB | 145 MiB | 41.5 s | 23.6 s |
| 1920 × 1080 | 1,243 MiB | 283 MiB | 111.2 s | 58.7 s |

To measure a single frame on Linux, run the following in a fresh Python
process for each size and revision. The peak includes Python and NumPy.
The CPU time covers the trace and post-processing. The command never
writes an image file.

```sh
python - <<'PYTHON'
import hashlib
import resource
import time

from kerrlens import get_preset, trace_scene

cfg = get_preset("einstein-ring").config
start = time.process_time()
pixels, stats = trace_scene(cfg, 1920, 1080)
print("CPU seconds", time.process_time() - start)
print("Peak MiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
print("RGB SHA-256", hashlib.sha256(pixels.tobytes()).hexdigest())
print(stats)
PYTHON
```

Run `python -m pytest -q tests/test_ray_batches.py` to compare split and
single-pass renders across all presets, including odd widths and a final
batch containing one pixel. This also checks optical filtering across strips.

The Python and Studio statistics separate captured, escaped, opaque and
unresolved pixels. Their counts sum to the image area. The spin-zero
regression checks the capture boundary against the conserved impact
parameter and compares every pixel with an 800-step render. The spin and
binary scenes remain educational approximations.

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

## Studio preview and PNG downloads

Run `kerrlens studio` and open the local address printed in the terminal.
The controls fit narrow windows. Resizing the page leaves the exported PNG
at 640 × 360 pixels.

While a frame is rendering, keep adjusting the controls. Each tab finishes
its current request and renders only the latest settings. A dimmed image
and its metrics belong to the previous frame. **Download PNG** becomes
available when the new image has decoded and its metrics are ready.
If the render fails, check that the server is running and select
**Retry Frame**. Your settings are preserved.

To test the Studio, install Node.js, Playwright and a Chromium browser.
Start the server on the default loopback address, then run the command
below in another terminal. The test waits for a real render, checks eight
widths from 320 to 1280 pixels, delays a response, simulates failures and
compares the downloaded PNG with the expected bytes. Set `STUDIO_BROWSER`
to `firefox` or `webkit` to run with that Playwright browser installed.
Playwright is only needed for the test.

```sh
node tests/check-studio.cjs http://127.0.0.1:8765
```

## GIF timing and export

Use `demo --fps 24` for a 24 fps timeline. The default is 10 fps. Accepted rates
are integers from 1 to 100. GIF stores time in 10 ms units. Rounding each frame
boundary keeps the cumulative error within 5 ms. For example, six frames at
24 fps take 250 ms. Identical frames may merge. Some viewers impose a longer
minimum delay, especially above 50 fps.

The encoder writes a temporary GIF alongside the destination, then replaces
the target once encoding succeeds. Use a regular file, allow room for the new
GIF and avoid concurrent writers. The frames are still held in memory.

Run `python -m pytest -q tests/test_gif_output.py` for the export checks.
