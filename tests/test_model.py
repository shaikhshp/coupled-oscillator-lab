from dataclasses import replace

import numpy as np
import pytest
from numpy.testing import assert_allclose

from oscillator_lab.analysis.modes import normal_modes
from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.forces import drive_force, force_breakdown
from oscillator_lab.physics.matrices import make_matrices


def chain(mass, ground, links):
    zeros = np.zeros(len(mass))
    return SystemConfig(mass, ground, links, zeros, zeros[1:], zeros, zeros, 0)


@pytest.mark.parametrize('field,value', [
    ('masses', []), ('masses', [0, 1]), ('masses', [np.inf, 1]),
    ('k_ground', [[1, 1]]), ('k_link', [0, 0]), ('b_ground', [-1, 0]),
    ('c_link', [-1]), ('drive_phase', [0, np.nan]), ('drive_amplitude', [1]),
    ('drive_omega', [0]), ('drive_omega', np.inf), ('drive_omega', -1),
])
def test_invalid_config(field, value):
    with pytest.raises(ValueError):
        replace(chain([1, 1], [9, 9], [4]), **{field: value})


@pytest.mark.parametrize('x,v', [([], []), ([1], [1, 2]), ([[1]], [0]), ([1], [np.nan])])
def test_invalid_initial_conditions(x, v):
    with pytest.raises(ValueError):
        InitialConditions(x, v)


def test_arrays_do_not_alias_inputs():
    a = np.array([1.])
    cfg = chain(a, a, [])
    ic = InitialConditions(a, a)
    a[0] = 42
    for field in (ic.x0, ic.v0, cfg.masses, cfg.k_ground):
        assert field[0] == 1
        with pytest.raises(ValueError):
            field.setflags(write=True)
    assert_allclose(make_matrices(cfg), [[[1]], [[0]], [[1]]])


def test_matrices_and_forces():
    cfg = SystemConfig([1, 2, 4], [1, 2, 3], [4, 5], [3, 2, 1], [1, 2],
                       [2, -3, 4], [0, -np.pi/2, np.pi/2], 2)
    m, c, k = make_matrices(cfg)
    assert_allclose(m, np.diag([1, 2, 4]))
    assert_allclose(c, [[4, -1, 0], [-1, 5, -2], [0, -2, 3]])
    assert_allclose(k, [[5, -4, 0], [-4, 11, -5], [0, -5, 8]])
    f = force_breakdown(np.pi/4, [1, 2, 0], [0, 2, -1], cfg)
    assert_allclose(f.spring, [3, -18, 10])
    assert_allclose(f.damping, [2, -12, 7])
    assert_allclose(f.drive, [0, -3, -4], atol=1e-15)
    assert_allclose(f.total, [5, -33, 13])
    assert_allclose(f.acceleration, [5, -16.5, 3.25])


def test_force_inputs_not_broadcast():
    cfg = chain([2], [3], [])
    with pytest.raises(ValueError):
        drive_force([0], cfg)
    with pytest.raises(ValueError):
        force_breakdown(0, [0], [[0]], cfg)
    with pytest.raises(ValueError):
        force_breakdown(0, [np.inf], [0], cfg)


def test_repeated_frequency_subspace_and_damping():
    cfg = replace(chain([1, 1, 2], [9, 9, 18], [4, 0]), b_ground=[1, 3, 4])
    modes = normal_modes(cfg)
    p = modes.phi
    m = np.diag([1, 1, 2])
    assert_allclose(modes.omega, [3, 3, np.sqrt(17)])
    assert_allclose(p.T @ m @ p, np.eye(3), atol=1e-14)
    low = p[:, :2]
    assert_allclose(low @ low.T @ m, [[.5,.5,0],[.5,.5,0],[0,0,1]], atol=1e-14)
    assert_allclose(modes.modal_damping, p.T @ np.diag([1, 3, 4]) @ p)
    assert_allclose(np.linalg.norm(modes.modal_damping[:2, 2]), 1)
    q, qdot = modes.project([2, 3, 4], [-1, 2, 7])
    assert_allclose(p @ q, [2, 3, 4])
    assert_allclose(p @ qdot, [-1, 2, 7])


def test_structural_zero_modes_and_weak_anchor():
    cfg = chain([1, 3, 2, 1, 1], [0, 0, 0, 1e-30, 0], [4, 0, 0, 1])
    modes = normal_modes(cfg)
    assert np.array_equal(modes.omega[:2], [0, 0])
    assert_allclose(modes.omega[2:], [np.sqrt(.5e-30), np.sqrt(2), np.sqrt(16/3)], atol=0)
    rigid = modes.phi[:, :2]
    projector = rigid @ rigid.T * cfg.masses
    expected = np.zeros((5, 5))
    expected[:2, :2] = [.25, .75]
    expected[2, 2] = 1
    assert_allclose(projector, expected)
