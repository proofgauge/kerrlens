"""Dark-mode local web studio for interactive general-relativistic black hole ray-tracing."""

from __future__ import annotations

import base64
import io
import json
from dataclasses import replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from kerrlens.physics import compute_metrics
from kerrlens.presets import PRESET_ORDER, PRESETS, get_preset
from kerrlens.renderer import render_frame

STUDIO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>kerrlens Studio — General-Relativistic Black Hole Ray-Tracer</title>
<style>
:root { color-scheme: dark; }
  :root {
    --bg: #07090f; --panel: #0e131f; --border: #1f2a40;
    --text: #e6eefc; --muted: #8ea2c4; --accent: #f59e0b; --accent2: #38bdf8;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    background: var(--bg); color: var(--text); display: grid;
    grid-template-columns: 330px 1fr; min-height: 100vh;
  }
  aside {
    background: var(--panel); border-right: 1px solid var(--border);
    padding: 20px; display: flex; flex-direction: column; gap: 14px;
  }
  h1 { margin: 0; font-size: 18px; letter-spacing: 0.06em; color: #fff; }
  .tag { font-size: 11px; color: var(--muted); margin-top: -8px; }
  label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--muted); }
  .row { display: flex; justify-content: space-between; align-items: center; }
  .val { color: var(--accent2); font-weight: 700; }
  select, input[type="range"] { width: 100%; accent-color: var(--accent); }
  select {
    background: #090d16; color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 8px; font-family: inherit; font-size: 12px;
  }
  .toggle { flex-direction: row; align-items: center; justify-content: space-between; }
  button {
    background: linear-gradient(135deg, #f59e0b, #ea580c); color: #090d16;
    border: none; border-radius: 6px; padding: 10px 12px; font-weight: 700;
    cursor: pointer; font-family: inherit; font-size: 12px;
  }
  button.secondary { background: #172033; color: var(--text); border: 1px solid var(--border); }
  button:disabled { opacity: 0.6; cursor: default; }
  .metrics {
    background: #090d16; border: 1px solid var(--border); border-radius: 8px;
    padding: 12px; font-size: 11px; line-height: 1.7; color: var(--muted);
  }
  .metrics b { color: var(--text); }
  main {
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 24px; gap: 14px;
  }
  .viewport {
    position: relative; max-width: 960px; width: 100%;
    border: 1px solid var(--border); border-radius: 10px; overflow: hidden;
    background: #03050a; box-shadow: 0 20px 60px rgba(0,0,0,0.65);
  }
  .viewport img { width: 100%; display: block; aspect-ratio: 16 / 9; }
  .previous #preview { opacity: 0.55; }
  .previous .metrics::before { content: "Previous frame"; display: block; color: var(--accent); }
  .status { font-size: 11px; color: var(--muted); }

@media (max-width: 900px) {
  body { grid-template-columns: minmax(0, 1fr); }
  aside, main { min-width: 0; padding: 14px; }
  .row { flex-wrap: wrap; gap: 6px; }
  label, input, select { min-width: 0; }
  .metrics { white-space: pre-wrap; overflow-wrap: anywhere; }
}
</style>
</head>
<body>
  <aside>
    <h1>KERRLENS STUDIO</h1>
    <div class="tag">General-Relativistic Black Hole Ray-Tracer</div>

    <label>
      <span>Spacetime Preset</span>
      <select id="preset"></select>
    </label>

    <label>
      <div class="row"><span>Kerr Spin (a*)</span><span class="val" id="spinVal">0.950</span></div>
      <input id="spin" type="range" min="0" max="0.998" step="0.002" value="0.95" />
    </label>

    <label>
      <div class="row"><span>Inclination (deg)</span><span class="val" id="incVal">84</span></div>
      <input id="inc" type="range" min="5" max="90" step="1" value="84" />
    </label>

    <label>
      <div class="row"><span>Camera Distance (r_s)</span><span class="val" id="distVal">15.5</span></div>
      <input id="dist" type="range" min="8" max="28" step="0.5" value="15.5" />
    </label>

    <label>
      <div class="row"><span>Disk Temperature (K)</span><span class="val" id="tempVal">6200</span></div>
      <input id="temp" type="range" min="2500" max="14000" step="100" value="6200" aria-describedby="diskNote" />
    </label>

    <label class="toggle">
      <span>Relativistic Doppler Beaming (g^4)</span>
      <input id="doppler" type="checkbox" checked aria-describedby="diskNote" />
    </label>
    <div class="status" id="diskNote" hidden>This preset has no disk. Temperature and beaming changes have no effect.</div>

    <button id="renderBtn">Ray-Trace Frame</button>
    <button id="downloadBtn" class="secondary" disabled>Download PNG</button>

    <div class="metrics" id="metricsBox">Loading GR metrics...</div>
  </aside>

  <main>
    <div class="viewport" aria-busy="true"><img id="preview" alt="kerrlens render" /></div>
    <div class="status" id="status" role="status">Ready.</div>
  </main>

<script>
const PRESETS = __PRESETS_JSON__;
const presetEl = document.getElementById("preset");
const spinEl = document.getElementById("spin");
const incEl = document.getElementById("inc");
const distEl = document.getElementById("dist");
const tempEl = document.getElementById("temp");
const dopplerEl = document.getElementById("doppler");
const previewEl = document.getElementById("preview");
const statusEl = document.getElementById("status");
const metricsEl = document.getElementById("metricsBox");
const renderBtn = document.getElementById("renderBtn");
const downloadBtn = document.getElementById("downloadBtn");
const viewport = document.querySelector(".viewport");

for (const p of PRESETS) {
  const opt = document.createElement("option");
  opt.value = p.key;
  opt.textContent = p.title + " (" + p.key + ")";
  presetEl.appendChild(opt);
}

function syncLabels() {
  document.getElementById("spinVal").textContent = Number(spinEl.value).toFixed(3);
  document.getElementById("incVal").textContent = Number(incEl.value).toFixed(0);
  document.getElementById("distVal").textContent = Number(distEl.value).toFixed(1);
  document.getElementById("tempVal").textContent = Number(tempEl.value).toFixed(0);
}

function applyPreset(key) {
  const p = PRESETS.find(x => x.key === key) || PRESETS[0];
  spinEl.value = p.spin;
  incEl.value = p.inclination_deg;
  distEl.value = p.distance_rs;
  tempEl.value = p.disk_temp_k;
  dopplerEl.checked = p.doppler_beaming;
  document.getElementById("diskNote").hidden = p.disk_enabled;
  syncLabels();
}

function parameters() {
  return new URLSearchParams({
    preset: presetEl.value,
    spin: spinEl.value,
    inclination: incEl.value,
    distance: distEl.value,
    temp: tempEl.value,
    doppler: dopplerEl.checked ? "1" : "0",
    width: "640",
    height: "360"
  });
}

function formatMetrics(m, s) {
  return (
    "<b>Event Horizon r_+</b>: " + m.r_horizon.toFixed(3) + " M<br/>" +
    "<b>Prograde Photon Orbit</b>: " + m.r_photon_prograde.toFixed(3) + " M<br/>" +
    "<b>Kerr ISCO r_ISCO</b>: " + m.r_isco.toFixed(3) + " M<br/>" +
    "<b>Shadow Radius r_sh</b>: " + m.r_shadow.toFixed(3) + " M<br/>" +
    "<b>Shadow Shift Delta_x</b>: " + m.shadow_shift_m.toFixed(3) + " M<br/>" +
    "<b>Left / right brightness</b>: " + s.doppler_asymmetry.toFixed(2) + "x<br/>" +
    "<b>Photon Ring Pixels</b>: " + Math.round(s.photon_ring_pixels) + "<br/>" +
    "<b>Unresolved rays</b> " + Number(s.unresolved_pixels)
  );
}

// Keep one request running and only the most recent edit waiting. Closing a
// fetch would still leave the server integrating rays for the abandoned frame.
let timer = null;
let running = false;
let revision = 0;
let pending = null;
let frame = null;

function scheduleRender(delay = 0) {
  syncLabels();
  clearTimeout(timer);
  pending = null;
  revision++;
  downloadBtn.disabled = true;
  renderBtn.disabled = true;
  renderBtn.textContent = "Ray-Trace Frame";
  viewport.setAttribute("aria-busy", "true");
  document.body.classList.toggle("previous", !!frame);
  statusEl.textContent = "Waiting to render the latest settings...";
  const enqueue = () => {
    pending = { revision, query: parameters() };
    renderNext();
  };
  if (delay) timer = setTimeout(enqueue, delay);
  else enqueue();
}

async function renderNext() {
  if (running || !pending) return;
  const job = pending;
  pending = null;
  running = true;
  const t0 = performance.now();
  statusEl.textContent = "Integrating RK4 null geodesics...";
  try {
    const res = await fetch("/api/render?" + job.query);
    if (!res.ok) throw new Error("Render request failed");
    const data = await res.json();
    if (job.revision !== revision) return;
    if (data.preset !== job.query.get("preset")) throw new Error("Unexpected preset");
    const metrics = formatMetrics(data.metrics, data.stats);
    const image = new Image();
    image.src = "data:image/png;base64," + data.image_b64;
    await image.decode();
    if (job.revision !== revision) return;
    frame = { src: image.src, preset: data.preset };
    previewEl.src = frame.src;
    metricsEl.innerHTML = metrics;
    document.body.classList.remove("previous");
    downloadBtn.disabled = false;
    statusEl.textContent = "Rendered in " + Math.round(performance.now() - t0) + " ms";
  } catch {
    if (job.revision !== revision) return;
    if (!frame) metricsEl.textContent = "No frame yet.";
    renderBtn.textContent = "Retry Frame";
    statusEl.textContent = "Render failed. Check the local server and select Retry Frame.";
  } finally {
    running = false;
    if (job.revision === revision) {
      viewport.setAttribute("aria-busy", "false");
      renderBtn.disabled = false;
    }
    renderNext();
  }
}

presetEl.addEventListener("change", () => { applyPreset(presetEl.value); scheduleRender(); });
for (const el of [spinEl, incEl, distEl, tempEl, dopplerEl]) {
  el.addEventListener("input", () => scheduleRender(120));
}
renderBtn.addEventListener("click", () => scheduleRender());
downloadBtn.addEventListener("click", () => {
  if (downloadBtn.disabled || !frame) return;
  const a = document.createElement("a");
  a.href = frame.src;
  a.download = "kerrlens-" + frame.preset + ".png";
  a.click();
});

applyPreset(presetEl.value);
scheduleRender();
</script>
</body>
</html>
"""


def _preset_payload() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for key in PRESET_ORDER:
        spec = PRESETS[key]
        c = spec.config
        items.append(
            {
                "key": spec.key,
                "title": spec.title,
                "subtitle": spec.subtitle,
                "spin": c.spin,
                "inclination_deg": c.inclination_deg,
                "distance_rs": c.distance_rs,
                "disk_temp_k": c.disk_temp_k,
                "disk_enabled": c.disk_enabled,
                "doppler_beaming": c.doppler_beaming,
            }
        )
    return items


def build_studio_html() -> str:
    """Return the complete self-contained HTML for kerrlens studio."""
    return STUDIO_HTML.replace("__PRESETS_JSON__", json.dumps(_preset_payload()))


def render_api_response(params: dict[str, list[str]]) -> dict[str, Any]:
    """Handle /api/render query parameters and return JSON payload with base64 PNG."""
    preset_key = params.get("preset", [PRESET_ORDER[0]])[0]
    spec = get_preset(preset_key)
    cfg = spec.config

    if "spin" in params:
        cfg = replace(cfg, spin=float(params["spin"][0]))
    if "inclination" in params:
        cfg = replace(cfg, inclination_deg=float(params["inclination"][0]))
    if "distance" in params:
        distance = float(params["distance"][0])
        if not 6 <= distance <= 40:
            raise ValueError("studio distance must be in [6, 40]")
        cfg = replace(cfg, distance_rs=distance)
    if "temp" in params:
        temp = float(params["temp"][0])
        if not 1500 <= temp <= 25000:
            raise ValueError("studio temperature must be in [1500, 25000] K")
        cfg = replace(cfg, disk_temp_k=temp)
    if "doppler" in params:
        cfg = replace(cfg, doppler_beaming=params["doppler"][0] not in ("0", "false", "False"))

    width = max(160, min(1280, int(params.get("width", ["640"])[0])))
    height = max(90, min(720, int(params.get("height", ["360"])[0])))

    img, stats = render_frame(cfg, width=width, height=height, show_hud=True)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    m = compute_metrics(cfg)
    return {
        "preset": spec.key,
        "image_b64": b64,
        "metrics": {
            "spin": m.spin,
            "r_horizon": m.r_horizon,
            "r_photon_prograde": m.r_photon_prograde,
            "r_isco": m.r_isco,
            "r_shadow": m.r_shadow,
            "shadow_shift_m": m.shadow_shift_m,
            "inclination_deg": m.inclination_deg,
            "distance_rs": m.distance_rs,
        },
        "stats": stats,
    }


def make_handler() -> type[BaseHTTPRequestHandler]:
    html_bytes = build_studio_html().encode("utf-8")

    class StudioHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.end_headers()
                self.wfile.write(html_bytes)
                return

            if parsed.path == "/api/presets":
                body = json.dumps(_preset_payload()).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed.path == "/api/render":
                try:
                    payload = render_api_response(parse_qs(parsed.query))
                    body = json.dumps(payload, allow_nan=False).encode("utf-8")
                    self.send_response(HTTPStatus.OK)
                except (KeyError, ValueError) as exc:
                    body = json.dumps({"error": str(exc)}).encode("utf-8")
                    self.send_response(HTTPStatus.BAD_REQUEST)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            self.send_error(HTTPStatus.NOT_FOUND)

    return StudioHandler


def run_studio(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Start the local dark-mode kerrlens Studio HTTP server."""
    server = ThreadingHTTPServer((host, port), make_handler())
    print(f"kerrlens studio running at http://{host}:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
