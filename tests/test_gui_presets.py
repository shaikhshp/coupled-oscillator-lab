"""Headless checks against closed-form motions and the documented baseline."""

import numpy as np
import pytest

from oscillator_lab.gui.presets import PRESETS, preset
from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.simulator import Simulator


def test_default_baseline():
    assert PRESETS[0] == 'Baseline'
    c, ic, h, method = preset(PRESETS[0])
    np.testing.assert_equal(c.masses, [1, 1])
    np.testing.assert_equal(c.k_ground, [9, 9])
    np.testing.assert_equal(c.k_link, [4])
    np.testing.assert_equal(c.b_ground, [0.2, 0.2])
    np.testing.assert_equal(c.c_link, [0])
    np.testing.assert_equal(c.drive_amplitude, [1, 0])
    np.testing.assert_equal(c.drive_phase, [0, 0])
    np.testing.assert_equal(ic.x0, [0.1, 0])
    np.testing.assert_equal(ic.v0, [0, 0])
    assert (c.drive_omega, h, method) == (3, 0.005, 'rk4')


@pytest.mark.parametrize('name', PRESETS)
def test_each_preset_runs(name):
    c, ic, h, method = preset(name)
    assert isinstance(c, SystemConfig) and isinstance(ic, InitialConditions)
    assert np.isfinite(Simulator(c, ic, h, method).step()).all()


@pytest.mark.parametrize('name, expected', [
    ('Weak beating', lambda t: 0.05 * np.array([np.cos(3*t) + np.cos(np.sqrt(10)*t),
                                               np.cos(3*t) - np.cos(np.sqrt(10)*t)])),
    ('Pure in-phase mode', lambda t: np.array([0.1, 0.1]) * np.cos(3*t)),
    ('Pure anti-phase mode', lambda t: np.array([0.1, -0.1]) * np.cos(np.sqrt(17)*t)),
    ('Free-free drift', lambda t: np.array([0.1, 0.1]) * t),
    ('At rest', lambda t: np.zeros(2)),
    ('Antiresonance: particular motion (nonattracting)',
     lambda t: np.array([0, -0.25]) * np.cos(np.sqrt(13)*t)),
])
def test_motion(name, expected):
    sim = Simulator(*preset(name))
    for _ in range(4):
        for _ in range(100):
            sim.step()
        np.testing.assert_allclose(sim.y[:2], expected(sim.t), atol=5e-9, rtol=0)


def test_upper_mode_resonance():
    c, _, _, _ = preset('Resonance (upper mode)')
    assert c.drive_omega == pytest.approx(np.sqrt(17))
    assert c.drive_amplitude[0] > 0 and c.drive_amplitude[1] == 0
    assert np.all(c.b_ground > 0)


def test_strong_damping_exceeds_both_critical_rates():
    c, ic, _, _ = preset('Strong damping')
    assert np.all(c.b_ground > 2 * np.sqrt(17))
    assert not c.drive_amplitude.any() and ic.x0.any()


def test_four_mass_chain_has_one_anchor_and_three_links():
    c, ic, _, _ = preset('N=4 fixed-free chain')
    assert c.n == 4 and ic.x0.any()
    np.testing.assert_equal(c.k_ground, [4, 0, 0, 0])
    np.testing.assert_equal(c.k_link, [4, 4, 4])
