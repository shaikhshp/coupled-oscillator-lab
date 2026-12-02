"""Fixed-step contracts and failed-step rollback."""

import numpy as np
import pytest

from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.simulator import Simulator


def oscillator(k=1., b=0., force=0.):
    return SystemConfig(masses=[1.], k_ground=[k], k_link=[], b_ground=[b],
                        c_link=[], drive_amplitude=[force], drive_phase=[0.], drive_omega=0.)


@pytest.mark.parametrize('method', ['rk4', 'euler_cromer'])
def test_damping_can_limit_step_even_without_springs(method):
    with pytest.raises(ValueError, match='[Uu]nstable'):
        Simulator(oscillator(k=0., b=100.), InitialConditions([0.], [0.]), .03, method)


@pytest.mark.parametrize('h', [0., -1., np.inf, np.nan])
def test_invalid_timestep(h):
    with pytest.raises(ValueError):
        Simulator(oscillator(), InitialConditions([0.], [0.]), h)


def test_explicit_steps_use_old_powers_but_different_drift():
    config, initial = oscillator(k=4., b=1., force=3.), InitialConditions([1.], [2.])
    # a = 3 - 2 - 4 = -3, input power = 6, loss power = 4.
    with pytest.warns(RuntimeWarning, match='Euler'):
        euler = Simulator(config, initial, .1, 'euler')
    cromer = Simulator(config, initial, .1, 'euler_cromer')
    euler.step()
    cromer.step()
    np.testing.assert_allclose(euler.y, [1.2, 1.7, .6, .4])
    np.testing.assert_allclose(cromer.y, [1.17, 1.7, .6, .4])


def test_reset_restores_clock_and_augmented_state():
    sim = Simulator(oscillator(k=0., force=2.), InitialConditions([1.], [0.]), .1)
    for _ in range(10):
        sim.step()
    assert sim.t == 1.
    np.testing.assert_allclose(sim.y, [2., 2., 2., 0.])
    sim.reset()
    assert sim.t == sim.observables().balance == 0.
    np.testing.assert_array_equal(sim.y, [1., 0., 0., 0.])


def test_failed_candidate_preserves_state_and_time():
    sim = Simulator(oscillator(k=0., force=1e200), InitialConditions([0.], [0.]),
                    1., 'euler_cromer')
    before = sim.y
    with pytest.raises(FloatingPointError):
        sim.step()
    np.testing.assert_array_equal(sim.y, before)
    assert sim.t == 0.
