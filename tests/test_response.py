from dataclasses import replace

import numpy as np
import pytest

from oscillator_lab.analysis.response import harmonic_response
from oscillator_lab.physics.config import SystemConfig


BASE = SystemConfig([1, 1], [9, 9], [4], [0, 0], [0], [1, 0], [0, 0], 3)


def test_two_mass_determinant():
    cfg = replace(BASE, masses=[1, 2], b_ground=[.2, .3], drive_amplitude=[2, -1],
                  drive_phase=[.4, -.7])
    w = np.array([3., .5, 3., 4.])
    r = harmonic_response(cfg, w)
    a, b = 13 - w**2 + .2j*w, 13 - 2*w**2 + .3j*w
    f, g = 2*np.exp(.4j), -np.exp(-.7j)
    x, y = (b*f + 4*g)/(a*b - 16), (4*f + a*g)/(a*b - 16)
    expected = np.column_stack([x, y, (x + 2*y)/3])
    np.testing.assert_array_equal(r.omega, w)
    np.testing.assert_allclose(r.phasor, expected)
    np.testing.assert_allclose(r.amplitude, abs(expected))
    np.testing.assert_allclose(r.phase, np.angle(expected))
    assert np.all(r.status == 'ok') and np.all(r.residual < 1e-13)


def test_antiresonance():
    r = harmonic_response(BASE, [np.sqrt(13)])
    assert r.status[0] == 'ok' and np.isnan(r.phase[0, 0])
    np.testing.assert_allclose(r.phasor[0], [0, -.25, -.125], atol=1e-14)


@pytest.mark.parametrize('strength', [1., 1e-20])
def test_antiphase_com(strength):
    cfg = replace(BASE, drive_amplitude=[strength]*2, drive_phase=[0, np.pi])
    r = harmonic_response(cfg, [2])
    np.testing.assert_allclose(r.phasor[0]/strength, [1/13, -1/13, 0], atol=1e-15)
    assert np.isfinite(r.phase[0, :2]).all() and np.isnan(r.phase[0, -1])


def test_dc():
    cfg = replace(BASE, drive_amplitude=[2, 2], drive_phase=[np.pi/3, np.pi])
    r = harmonic_response(cfg, [0])
    assert r.status[0] == 'static' and np.isnan(r.phase).all()
    np.testing.assert_allclose(r.phasor[0], np.array([5, -22, -8.5])/153)


@pytest.mark.parametrize(('forces', 'links', 'status'), [
    ([1, -1], [4], 'static_nonunique'), ([1, 0], [4], 'static_incompatible'),
    ([1, -1], [0], 'static_incompatible'),
])
def test_free_dc(forces, links, status):
    cfg = replace(BASE, k_ground=[0, 0], k_link=links, drive_amplitude=forces)
    r = harmonic_response(cfg, [0])
    assert r.status[0] == status and np.isinf(r.condition[0])
    assert np.isnan(r.phasor).all() and np.isnan(r.residual[0])


def test_zero_drive_including_pole():
    r = harmonic_response(replace(BASE, drive_amplitude=[0, 0]), [0, 3, 5])
    assert (r.status == 'zero_drive').all() and (r.residual == 0).all()
    assert (r.phasor == 0).all() and (r.amplitude == 0).all() and np.isnan(r.phase).all()


@pytest.mark.parametrize('scale', [1e-22, 1., 1e22])
def test_scalar_pole_after_stiffness_inertia_cancellation(scale):
    cfg = SystemConfig([scale], [2*scale], [], [0], [], [scale], [0], 1)
    r = harmonic_response(cfg, [np.sqrt(2), np.sqrt(2)*(1+1e-13), 1])
    assert list(r.status) == ['singular', 'ill_conditioned', 'ok']
    assert np.isnan(r.amplitude[:2]).all() and np.isnan(r.residual[:2]).all()
    np.testing.assert_allclose(r.phasor[2], [1, 1])


def test_cycle_average_power_includes_link_dissipation():
    cfg = replace(BASE, b_ground=[.2, .5], c_link=[.3], drive_phase=[.7, -.4],
                  drive_amplitude=[1, 2])
    w = 3.8
    x = harmonic_response(cfg, [w]).phasor[0, :-1]
    theta = 2*np.pi*np.arange(128)[:, None]/128
    velocity = (1j*w*x*np.exp(1j*theta)).real
    force = cfg.drive_amplitude*np.cos(theta + cfg.drive_phase)
    supplied = (velocity*force).sum(axis=1).mean()
    loss = (.2*velocity[:, 0]**2 + .5*velocity[:, 1]**2
            + .3*(velocity[:, 1] - velocity[:, 0])**2).mean()
    assert loss > 0 and supplied == pytest.approx(loss, rel=1e-12)


@pytest.mark.parametrize('grid', [-1, [-1], [np.nan], [np.inf], [1j], [[1]]])
def test_invalid_grid(grid):
    with pytest.raises(ValueError):
        harmonic_response(BASE, grid)
