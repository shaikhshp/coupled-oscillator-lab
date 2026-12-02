from dataclasses import replace
from math import tau

import numpy as np
import pytest

from oscillator_lab.analysis import sweep
from oscillator_lab.analysis.steady_state import fit_steady_state
from oscillator_lab.physics.config import SystemConfig


SCALAR = SystemConfig([2], [18], [], [4], [], [2], [.7], 1.)


def test_scalar_sweep():
    progress = []
    for p in sweep.run_frequency_sweep(SCALAR, [3., 7.], h=.1, progress=progress.append):
        w = p.omega
        expected = 2*np.exp(.7j)/(18 - 2*w*w + 4j*w)
        assert p.status == 'converged' and p is progress[-1]
        np.testing.assert_allclose(p.phasor, [expected, expected], atol=1e-6, rtol=1e-3)
        assert p.effective_h <= tau/w/50 and p.windows >= 2
        assert p.end_time >= max(5*tau/w, 7.) + 10*tau/w - 1e-12
        assert np.all(p.rms <= 1e-6 + 1e-3*p.amplitude)
    assert [p.omega for p in progress] == [3., 7.]


def test_opposite_drives_cancel_in_com():
    cfg = SystemConfig([1, 2], [9, 18], [3], [2, 4], [0], [1, -1], [0, 0], 0)
    p, = sweep.run_frequency_sweep(cfg, [4.], h=.05)
    assert p.status == 'converged'
    assert min(p.amplitude[:2]) > .01
    assert p.amplitude[-1] < 1e-12 and np.isnan(p.phase[-1])


def test_cancel_mid_run():
    checks = iter([False, False, True])
    p, = sweep.run_frequency_sweep(SCALAR, [2, 3], cancel=lambda: next(checks))
    assert p.status == 'cancelled' and 0 < p.end_time < 1
    assert np.isnan(p.amplitude).all()


def test_extend_after_bad_window(monkeypatch):
    calls = []

    def fit(t, x, omega):
        calls.append(t)
        result = fit_steady_state(t, x, omega)
        return replace(result, rms=np.ones_like(result.rms)) if len(calls) == 1 else result

    monkeypatch.setattr(sweep, 'fit_steady_state', fit)
    p, = sweep.run_frequency_sweep(SCALAR, [3], h=.04)
    assert p.status == 'converged' and p.windows == 3
    np.testing.assert_allclose(np.diff(np.concatenate(calls)), p.effective_h)
    assert len(calls[0])*p.effective_h == pytest.approx(5*tau/3)


def test_synthetic_fit():
    t = np.arange(500)*.01 + 7
    result = fit_steady_state(t, 3 + .4*np.cos(5*t - .8), 5)
    np.testing.assert_allclose(result.offset, 3)
    np.testing.assert_allclose(result.phase, -.8)
    np.testing.assert_allclose(result.amplitude, .4)
    assert result.rms[0] < 1e-14
    with pytest.raises(ValueError):
        fit_steady_state([0, 1, 3], [0, 1, 0], 1)


def test_static_and_exceptions():
    dc, = sweep.run_frequency_sweep(SCALAR, [0])
    assert dc.status == 'static' and np.isnan(dc.phase).all()
    np.testing.assert_allclose(dc.phasor, 2*np.cos(.7)/18)
    for changes, w, settings, status in [
        ({'k_ground': [0]}, 0, {}, 'static_incompatible'),
        ({'b_ground': [0]}, 3, {}, 'nondecaying'),
        ({'drive_amplitude': [0]}, 3, {}, 'no_drive'),
        ({}, 3, {'max_duration': .5}, 'unconverged'),
        ({}, 3, {'h': 1e-20}, 'unsafe'),
    ]:
        p, = sweep.run_frequency_sweep(replace(SCALAR, **changes), [w], **settings)
        assert p.status == status and np.isnan(p.phase).all()


def test_single_window_quality_is_not_a_settling_claim():
    t = np.arange(500)*.01
    bad = fit_steady_state(t, np.cos(3*t) + .1*np.cos(5*t), 3.)
    assert bad.status == 'poor_fit' and np.isnan(bad.phase).all()
    short = fit_steady_state(t*1e-6, np.ones(500), 3.)
    assert short.status == 'ill_conditioned' and np.isnan(short.phase).all()


@pytest.mark.parametrize('grid,settings', [([-1], {}), ([np.inf], {}), ([[1]], {}),
                                          ([1], {'h': 0}), ([1], {'max_duration': np.nan})])
def test_invalid_grid_or_settings(grid, settings):
    with pytest.raises(ValueError):
        list(sweep.run_frequency_sweep(SCALAR, grid, **settings))
