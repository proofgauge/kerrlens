"""GIF timing and publication. The format measures time in centiseconds."""

from __future__ import annotations

from collections.abc import Iterable
from numbers import Integral
from pathlib import Path

from PIL import Image

from kerrlens._output import staged_image


def validate(count: int, fps: int) -> None:
    """Check the request before spending time on the simulation."""
    if isinstance(fps, bool) or not isinstance(fps, Integral) or not 1 <= fps <= 100:
        raise ValueError("GIF frame rate must be an integer from 1 to 100 fps")
    if isinstance(count, bool) or not isinstance(count, Integral) or count < 1:
        raise ValueError("GIF needs at least one frame")


def delays(count: int, fps: int) -> list[int]:
    """Return Pillow delays in ms, rounding frame boundaries to the nearest tick."""
    validate(count, fps)
    rate = int(fps)
    result = []
    previous = 0
    for i in range(1, count + 1):
        end = (100 * i + rate // 2) // rate
        result.append(10 * (end - previous))
        previous = end
    return result


def save(path: str | Path, frames: Iterable[Image.Image], fps: int) -> Path:
    """Consume the flyby iterator only after checking the output path."""
    target = Path(path)
    with staged_image(target, ".gif") as pending:
        images = list(frames)
        timing = delays(len(images), fps)
        images[0].save(
            pending,
            format="GIF",
            save_all=True,
            append_images=images[1:],
            duration=timing,
            loop=0,
            optimize=True,
        )
    return target
