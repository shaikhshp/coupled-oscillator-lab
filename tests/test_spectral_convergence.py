import numpy as np
import pytest

from oscillator_lab.analysis.convergence import compare_convergence
from oscillator_lab.analysis.spectrum import amplitude_spectrum, mass_com_spectrum
from oscillator_lab.physics.config import InitialConditions, SystemConfig


@pytest.mark.parametrize('n', [31, 32])
def test_last_bin_and_dc(n):
    j = np.arange(n)
    k = n // 2
    result = amplitude_spectrum(.125*j, 5 + 3*np.cos(2*np.pi*k*j/n),
                                window=None, remove_mean=False)
    assert result.resolution_hz == pytest.approx(8/n)
    assert result.nyquist_hz == 4
    assert result.frequency_hz[-1] == pytest.approx(8*k/n)
    assert result.omega_rad_s[-1] == pytest.approx(2*np.pi*8*k/n)
    np.testing.assert_allclose(result.amplitude[[0, -1]], [5, 3])
    np.testing.assert_allclose(result.amplitude[1:-1], 0, atol=1e-13)


def test_periodic_hann_and_mass_weighted_cancellation():
    t = np.arange(64) / 64
    y = np.sin(2*np.pi*8*t + .3)
    result = mass_com_spectrum(t, np.column_stack((2*y + 5, -y - 1)), [1, 2])
    np.testing.assert_allclose(result.amplitude[8], [2, 1, 0], atol=1e-14)
    np.testing.assert_allclose(result.amplitude[7], [1, .5, 0], atol=1e-14)
    np.testing.assert_allclose(result.amplitude[0], 0, atol=1e-14)


@pytest.mark.parametrize('t', [[0], [0, 1, 2.01], [1, 1], [1, 0], [0, np.nan]])
def test_invalid_grid(t):
    with pytest.raises(ValueError):
        amplitude_spectrum(t, np.ones(len(t)))


def test_independent_sho():
    config = SystemConfig([2], [8], [], [0], [], [0], [0], 0)
    initial = InitialConditions([.3], [.4])

    def exact(t):
        np.testing.assert_allclose(t, np.arange(51) * .04)
        c, s = np.cos(2*t[:, None]), np.sin(2*t[:, None])
        return .3*c + .2*s, -.6*s + .4*c

    with pytest.warns(RuntimeWarning, match='Euler'):
        rows = compare_convergence(config, initial, exact, sample_dt=.04, intervals=50,
                                   substeps=(1, 2, 6))
    for method, order in [('euler', 1), ('euler_cromer', 1), ('rk4', 4)]:
        coarse, middle, fine = [r for r in rows if r.method == method]
        assert coarse.x_order is None
        assert fine.x_order == pytest.approx(order, abs=.12)
        assert fine.v_order == pytest.approx(order, abs=.12)
        assert fine.balance_order == pytest.approx(5 if method == 'rk4' else 1, abs=.12)
        assert fine.balance_scaled == pytest.approx(fine.balance_error_J / .52)
        assert fine.x_order == pytest.approx(np.log(middle.x_error_m/fine.x_error_m)/np.log(3))
    # Euler multiplies SHO energy by 1 + (omega*h)^2 each step.
    assert rows[0].balance_scaled == pytest.approx((1+.08**2)**50 - 1)


def test_work_is_not_balance_error():
    config = SystemConfig([1], [0], [], [0], [], [1], [0], 0)
    initial = InitialConditions([0], [0])
    with pytest.warns(RuntimeWarning, match='Euler'):
        rows = compare_convergence(config, initial, lambda t: (.5*t[:, None]**2, t[:, None]),
                                   sample_dt=.25, intervals=4, energy_scale_J=.5)
    assert rows[-1].balance_error_J == pytest.approx(0, abs=1e-15)
    assert rows[-1].v_order is None
