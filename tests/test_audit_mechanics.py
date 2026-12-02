import numpy as np
import pytest

from oscillator_lab.analysis.energy import observables
from oscillator_lab.analysis.modes import normal_modes
from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.forces import force_breakdown
from oscillator_lab.physics.matrices import make_matrices
from oscillator_lab.physics.ode import rhs
from oscillator_lab.physics.simulator import Simulator


def test_common_motion_has_only_ground_forces_and_heat():
    cfg = SystemConfig([2, 3], [1, 1], [1e18], [1, 1], [1e18], [0, 0], [0, 0], 0)
    y = np.array([2., 2., 3., 3., 0., 0.])
    # Neither link is strained. Both masses feel -2 N elastic and -3 N drag.
    np.testing.assert_allclose(force_breakdown(0, y[:2], y[2:4], cfg).total, [-5, -5])
    np.testing.assert_allclose(rhs(0, y, cfg), [3, 3, -2.5, -5/3, 0, 18])
    assert observables(0, y, cfg, make_matrices(cfg), 0).P_loss == 18


def test_weak_link_and_rigid_translation():
    mass = np.array([1., 2., 3.])
    cfg = SystemConfig(mass, [0]*3, [1e-15, 1], [1]*3, [1e18]*2, [0]*3, [0]*3, 0)
    modes = normal_modes(cfg)
    # Weak-link limit: mass 1 oscillates against a rigid pair of mass 5.
    np.testing.assert_allclose(modes.omega[:2], [0, np.sqrt(1.2e-15)], atol=0, rtol=1e-12)
    np.testing.assert_allclose(modes.phi.T @ (mass[:, None]*modes.phi), np.eye(3), atol=1e-14)
    # Uniform speed stretches no dashpots; only the three ground dampers count.
    assert modes.modal_damping[0, 0] == pytest.approx(3/6)
    np.testing.assert_allclose(modes.energies([0]*3, [1]*3), [3, 0, 0], atol=1e-28)


@pytest.mark.parametrize('method', ['rk4', 'euler_cromer'])
@pytest.mark.parametrize('k,b,scale', [(1, 0, 'mode'), (0, 1, 'decay')])
def test_stable_but_underresolved(method, k, b, scale):
    cfg = SystemConfig([1], [k], [], [b], [], [0], [0], 0)
    with pytest.warns(RuntimeWarning, match=scale):
        Simulator(cfg, InitialConditions([1], [1]), 1., method)


def test_rk4_work_and_heat_refine_at_fourth_order():
    # v' = 1-v with v(0)=0. At t=1 integrate v and v^2 independently.
    cfg = SystemConfig([1], [0], [], [1], [], [1], [0], 0)
    expected = [np.exp(-1), 1-2*(1-np.exp(-1))+(1-np.exp(-2))/2]
    errors = []
    for steps in (10, 20, 40):
        sim = Simulator(cfg, InitialConditions([0], [0]), 1/steps)
        for _ in range(steps):
            sim.step()
        errors.append(abs(sim.y[-2:] - expected))
    orders = np.log2(np.array(errors[:-1])/errors[1:])
    np.testing.assert_allclose(orders, 4, atol=.2, rtol=0)
