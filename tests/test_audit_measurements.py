"""Regression checks at the boundary between measurements and theory."""

from dataclasses import replace
from math import tau

import numpy as np
import pytest

from oscillator_lab.analysis import sweep
from oscillator_lab.analysis.response import harmonic_response
from oscillator_lab.analysis.spectrum import mass_com_spectrum
from oscillator_lab.analysis.steady_state import fit_steady_state
from oscillator_lab.physics.config import SystemConfig


BASE = SystemConfig([1, 1], [9, 9], [4], [2, 2], [0], [1, 0], [0, 0], 3)


@pytest.mark.parametrize('k,force,status', [
    ([1, 1e-13], [1, 1], 'ill_conditioned'),
    ([1, 0], [1, 1e-15], 'static_incompatible'),
    ([1, 0], [1, 0], 'static_nonunique'),
])
def test_static_screen(k, force, status):
    cfg = replace(BASE, k_ground=k, k_link=[0], drive_amplitude=force)
    theory = harmonic_response(cfg, [0])
    point, = sweep.run_frequency_sweep(cfg, [0])
    assert theory.status[0] == point.status == status
    assert np.isnan(point.phasor).all() and np.isnan(point.phase).all()


def test_undamped_mode_with_lossy_dashpot():
    cfg = replace(BASE, b_ground=[0, 0], c_link=[1])
    theory = harmonic_response(cfg, [2, 3])
    assert list(theory.status) == ['ok', 'singular']
    assert [p.status for p in sweep.run_frequency_sweep(cfg, [2, 3])] == ['nondecaying']*2


def test_unrepresentable_row_does_not_abort_grid():
    result = harmonic_response(BASE, [1e200, 2])
    assert list(result.status) == ['unsafe', 'ok']
    assert np.isnan(result.amplitude[0]).all()
    assert result.residual[1] < 1e-14


@pytest.mark.parametrize('hz', [5, 8])
def test_nyquist_and_alias(hz):
    t = np.arange(100)*.1
    with pytest.raises(ValueError, match='Nyquist'):
        fit_steady_state(t, np.cos(tau*2*t), tau*hz)


def test_dc_bias_cannot_pass_as_settled(monkeypatch):
    def biased(t, x, w):
        return fit_steady_state(t, x+10, w)

    monkeypatch.setattr(sweep, 'fit_steady_state', biased)
    point, = sweep.run_frequency_sweep(BASE, [3], h=.02, max_duration=45)
    assert point.windows >= 2 and point.status == 'unconverged'
    assert np.isnan(point.phasor).all()


def test_final_window_cancellation(monkeypatch):
    fits = []
    published = []

    def record(t, x, w):
        fits.append(t)
        return fit_steady_state(t, x, w)

    monkeypatch.setattr(sweep, 'fit_steady_state', record)
    p, = sweep.run_frequency_sweep(BASE, [3, 4], h=.02, cancel=lambda: len(fits) == 2,
                                   on_window=lambda *args: published.append(args))
    assert p.status == 'cancelled' and not published and np.isnan(p.phasor).all()
    times = np.concatenate(fits)
    np.testing.assert_allclose(np.diff(times), p.effective_h)
    assert times[-1] + p.effective_h - times[0] == pytest.approx(10*tau/3)


@pytest.mark.parametrize('n', [63, 64])
@pytest.mark.parametrize('window', [None, 'hann'])
def test_one_sided_normalization_and_com(n, window):
    t = np.arange(n)
    x = 2 + 3*np.cos(tau*8*t/n + .7)
    spec = mass_com_spectrum(t, np.column_stack((x, -x)), [1e308]*2,
                             window=window, remove_mean=False)
    np.testing.assert_allclose(spec.amplitude[[0, 8]], [[2, 2, 0], [3, 3, 0]], atol=1e-13)
    if window is None or n % 2 == 0:
        # Odd rectangular records have no Nyquist bin: double the final bin.
        last = np.cos(tau*(n//2)*t/n)
        peak = mass_com_spectrum(t, last[:, None], [1], window=window)
        assert peak.amplitude[-1, 0] == pytest.approx(1)
