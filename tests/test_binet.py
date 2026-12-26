"""Check RK4 against independent quadrature of the radial first integral."""

import json
import math

import numpy as np
import pytest

from kerrlens import integrate_binet_geodesic
from kerrlens.cli import main


def bend_by_quadrature(periapsis, rs):
    # x = r_min/r = 1-t^2 removes the square-root singularity at periapsis.
    nodes, weights = np.polynomial.legendre.leggauss(96)
    x = 1 - ((1 + nodes) / 2) ** 2
    return 2 * np.dot(weights, (1 + x - (rs / periapsis) * (1 + x + x*x))**(-.5)) - math.pi


@pytest.mark.parametrize("rmin", [3.2, 4, 6, 30])
@pytest.mark.parametrize("factor", [1.01, 1.5, 20])
def test_finite_start_does_not_bias_asymptotic_bend(rmin, factor):
    b = rmin / math.sqrt(1 - 2 / rmin)
    captured, r, bend, phi, radii = integrate_binet_geodesic(b, r_start=factor*rmin, steps=3200)
    assert not captured
    assert r == pytest.approx(rmin, abs=2e-9)
    assert bend == pytest.approx(bend_by_quadrature(rmin, 2), abs=1e-8)
    assert np.min(radii) == r and np.isinf(radii[-1])
    assert np.all(np.diff(phi) > 0)


@pytest.mark.parametrize("b", [0., 1., 5.])
def test_capture_stops_at_horizon(b):
    captured, r, _, _, radii = integrate_binet_geodesic(b)
    assert captured and r == radii[-1] == 2


@pytest.mark.parametrize("kwargs", [{"steps": 0}, {"r_start": 3}, {"max_phi": math.nan}])
def test_invalid_domain(kwargs):
    with pytest.raises(ValueError):
        integrate_binet_geodesic(5., **kwargs)


def test_impossible_and_truncated_rays_are_not_escapes():
    with pytest.raises(ValueError, match="cannot reach"):
        integrate_binet_geodesic(100., r_start=8)
    with pytest.raises(RuntimeError, match="still in flight"):
        integrate_binet_geodesic(7., max_phi=.1)


def test_cli_ray(capsys):
    assert main(["ray", "--impact", str(math.sqrt(54)), "--start", "8"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["deflection_rad"] == pytest.approx(bend_by_quadrature(6, 2))
    assert main(["ray", "--impact", "4"]) == 0
    assert json.loads(capsys.readouterr().out)["deflection_rad"] is None
    with pytest.raises(SystemExit) as exc:
        main(["ray", "--impact", "5", "--max-phi", ".01"])
    assert exc.value.code == 2
