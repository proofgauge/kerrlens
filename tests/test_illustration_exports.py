"""Check HUD labels and publication using small synthetic backgrounds."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageSequence

from kerrlens import cli, renderer, studio
from kerrlens.presets import get_preset


@pytest.fixture
def labels(monkeypatch):
    recorded = []
    original = ImageDraw.ImageDraw.text

    def trace(cfg, width, height):
        stats = dict(doppler_asymmetry=1.25, shadow_fraction=.1, unresolved_pixels=0, step_budget=10)
        return np.full((height, width, 3), 24, np.uint8), stats

    def measure(draw, pos, text, *args, **kw):
        if text:
            box = draw.textbbox(pos, text, font=kw["font"])
            assert 0 <= box[0] < box[2] <= draw._image.width, text
            assert 0 <= box[1] < box[3] <= draw._image.height, text
            recorded.append(text)
        return original(draw, pos, text, *args, **kw)

    monkeypatch.setattr(renderer, "trace_scene", trace)
    monkeypatch.setattr(ImageDraw.ImageDraw, "text", measure)
    return recorded


@pytest.mark.parametrize(
    ("preset", "edits", "expected", "stale"),
    [
        ("einstein-ring", {"spin": ["0.8"]}, "a*=0.800", "Pure Schwarzschild"),
        ("extreme-kerr", {"spin": ["0.2"]}, "a*=0.200", "a*=0.998"),
        ("gargantua-edge", {"doppler": ["0"]}, "Doppler off", "Pure Lens"),
        ("polar-quasar", {}, "inc=18 deg", "15 deg"),
    ],
)
def test_studio_labels_use_rendered_settings(labels, preset, edits, expected, stale):
    data = studio.render_api_response({"preset": [preset], **edits})
    caption = " ".join(labels)
    assert expected in caption and stale not in caption
    assert f"a*={data['metrics']['spin']:.3f}" in caption


def test_explicit_headings_and_clean_frame(labels):
    cfg = replace(get_preset("extreme-kerr").config, spin=.2)
    renderer.render_frame(cfg, title="Comparison B", subtitle="Classroom illustration")
    assert labels[:2] == ["Comparison B", "Classroom illustration"]
    labels.clear()
    raw, _ = renderer.render_frame(cfg, 128, 72, show_hud=False)
    assert not labels and raw.tobytes() == bytes([24]) * (128 * 72 * 3)


def test_diskless_controls_do_not_relabel_the_lens(labels):
    query = {"preset": ["einstein-ring"], "width": ["320"], "height": ["180"]}
    original = studio.render_api_response(query)
    edited = studio.render_api_response({**query, "temp": ["8000"], "doppler": ["1"]})
    assert original["image_b64"] == edited["image_b64"]


def test_small_hud_sheet_and_flyby_keep_complete_labels(labels, tmp_path):
    cfg = get_preset("gargantua-edge").config
    for w, h in ((128, 72), (160, 90), (320, 180), (480, 270)):
        renderer.render_frame(cfg, w, h)
        assert labels[-1].startswith("a*=0.950") and "inc=84 deg" in labels[-1]
    renderer.render_proof_sheet(tmp_path / "sheet.PNG", 160, 90)
    gif = renderer.render_demo_gif(tmp_path / "clip.gif", width=160, height=90, frames=4, fps=8)
    with Image.open(gif) as animation:
        assert sum(frame.info["duration"] for frame in ImageSequence.Iterator(animation)) == 500


@pytest.mark.parametrize("command", ["render", "sheet", "demo"])
def test_rejects_wrong_format_before_tracing(tmp_path, monkeypatch, command):
    target = tmp_path / ("previous.png" if command == "demo" else "previous.gif")
    target.write_bytes(b"prior")
    monkeypatch.setattr(renderer, "trace_scene", lambda *a, **kw: pytest.fail("unexpected trace"))
    with pytest.raises(SystemExit) as exc:
        cli.main([command, "--out", str(target)])
    assert exc.value.code == 2 and target.read_bytes() == b"prior"


@pytest.mark.parametrize("command", ["render", "sheet"])
@pytest.mark.parametrize("competing", [False, True])
def test_png_failure_keeps_prior_or_newer_file(labels, tmp_path, monkeypatch, command, competing):
    out = tmp_path / "plate.png"
    out.write_bytes(b"prior")

    def interrupted(self, dest, **kwargs):
        Path(dest).write_bytes(b"partial")
        if competing:
            out.write_bytes(b"other edit")
        else:
            raise OSError("disk full")

    monkeypatch.setattr(Image.Image, "save", interrupted)
    prefix = "--panel-" if command == "sheet" else "--"
    with pytest.raises(SystemExit) as exc:
        cli.main([command, prefix + "width", "160", prefix + "height", "90", "--out", str(out)])
    assert exc.value.code == 2
    assert out.read_bytes() == (b"other edit" if competing else b"prior")
    assert list(tmp_path.iterdir()) == [out]


def test_publication_never_writes_through_an_alias(labels, tmp_path):
    source = tmp_path / "original"
    source.write_bytes(b"untouched")
    alias = tmp_path / "alias.png"
    other = tmp_path / "other.png"
    try:
        alias.symlink_to(source)
        other.hardlink_to(source)
    except OSError:
        pytest.skip("Filesystem links unavailable")
    args = ["render", "--width", "160", "--height", "90", "--out"]
    with pytest.raises(SystemExit) as exc:
        cli.main([*args, str(tmp_path / "new" / ".." / alias.name)])
    assert exc.value.code == 2 and alias.is_symlink()
    assert cli.main([*args, str(other)]) == 0
    with Image.open(other) as result:
        result.verify()
    assert source.read_bytes() == b"untouched"
