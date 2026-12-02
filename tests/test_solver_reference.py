"""Trajectory-level reference checks; run with pytest -s for measured errors."""

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.simulator import Simulator


def config(**changes):
    fields = dict(masses=(1., 1.), k_ground=(9., 9.), k_link=(4.,),
                  b_ground=(0., 0.), c_link=(0.,), drive_amplitude=(0., 0.),
                  drive_phase=(0., 0.), drive_omega=3.)
    fields.update(changes)
    return SystemConfig(**fields)


def history(sim, steps, h, *fields):
    states, samples, times = [], [], []
    for i in range(steps + 1):
        if i:
            sim.step()
        times.append(sim.t)
        states.append(sim.y.copy())
        if fields:
            obs = sim.observables()
            samples.append([getattr(obs, name) for name in fields])
    grid = np.arange(steps + 1) * h
    np.testing.assert_allclose(times, grid, rtol=0, atol=5e-12)
    return grid, np.asarray(states), np.asarray(samples).T


def check_error(label, actual, expected, limit):
    error = np.max(np.abs(actual - expected))
    print(f'{label}: max absolute error {error:.4e} (limit {limit:g})')
    assert error < limit, label


def sho(t, x0, v0, omega):
    if omega == 0:
        return x0 + v0*t, np.full_like(t, v0)
    c, s = np.cos(omega*t), np.sin(omega*t)
    return x0*c + v0*s/omega, v0*c - x0*omega*s


def test_single_mass_sho():
    cfg = SystemConfig([2.], [8.], [], [0.], [], [0.], [0.], 0.)
    sim = Simulator(cfg, InitialConditions([.2], [-.1]))
    t, y, _ = history(sim, 400, .005)
    x, v = sho(t, .2, -.1, 2.)
    check_error('single SHO x [m]', y[:, 0], x, 1e-9)
    check_error('single SHO v [m/s]', y[:, 1], v, 1e-9)


def test_asymmetric_forced_dop853_and_reset():
    cfg = config(masses=(1.2, .8), k_ground=(5., 8.), k_link=(2.,),
                 b_ground=(.15, .32), c_link=(.24,), drive_amplitude=(.7, .4),
                 drive_phase=(.35, -.6), drive_omega=2.1)
    y0 = np.array([.12, -.08, -.19, .14, 0., 0.])
    sim = Simulator(cfg, InitialConditions(y0[:2].copy(), y0[2:4].copy()))
    t, y, (energy, balance) = history(sim, 1600, .005, 'E', 'balance')

    def scalar_rhs(t, state):
        x1, x2, v1, v2, _, _ = state
        f1 = .7*np.cos(2.1*t + .35)
        f2 = .4*np.cos(2.1*t - .6)
        link = 2*(x2-x1) + .24*(v2-v1)
        return (v1, v2, (f1-5*x1-.15*v1+link)/1.2,
                (f2-8*x2-.32*v2-link)/.8, f1*v1+f2*v2,
                .15*v1**2 + .32*v2**2 + .24*(v2-v1)**2)

    ref = solve_ivp(scalar_rhs, (0, t[-1]), y0, t_eval=t, method='DOP853',
                    rtol=1e-12, atol=1e-14)
    assert ref.success, ref.message
    for name, index in [('x', slice(2)), ('v', slice(2, 4)), ('W', 4), ('Q', 5)]:
        check_error(f'forced {name} vs DOP853', y[:, index], ref.y.T[:, index], 5e-8)
    x1, x2, v1, v2, work, heat = y.T
    mechanical = (1.2*v1**2 + .8*v2**2 + 5*x1**2 + 8*x2**2 + 2*(x2-x1)**2)/2
    residual = mechanical - mechanical[0] - work + heat
    check_error('forced E [J]', energy, mechanical, 1e-12)
    check_error('reported balance [J]', balance, residual, 1e-13)
    check_error('forced energy budget [J]', residual, 0., 5e-8)
    sim.reset()
    assert sim.t == 0
    np.testing.assert_array_equal(sim.y, y0)
    assert sim.observables().balance == pytest.approx(0., abs=1e-14)


def test_baseline_beats_30_seconds():
    sim = Simulator(config(), InitialConditions((.1, 0.), (0., 0.)))
    t, y, (energy,) = history(sim, 6000, .005, 'E')
    s, ds = sho(t, .05, 0., 3.)
    a, da = sho(t, .05, 0., np.sqrt(17))
    check_error('beats x [m]', y[:, :2], np.column_stack((s+a, s-a)), 1e-7)
    check_error('beats v [m/s]', y[:, 2:4], np.column_stack((ds+da, ds-da)), 3e-7)
    check_error('beats E [J]', energy, .065, 2e-9)


@pytest.mark.parametrize('sign,omega', [(1, 3.), (-1, np.sqrt(17))])
def test_pure_mode(sign, omega):
    shape = np.array([1, sign])
    sim = Simulator(config(), InitialConditions(.1*shape, .07*shape))
    t, y, _ = history(sim, 800, .005)
    x, v = sho(t, .1, .07, omega)
    check_error('pure mode x', y[:, :2], x[:, None]*shape, 2e-8)
    check_error('pure mode v', y[:, 2:4], v[:, None]*shape, 5e-8)


@pytest.mark.parametrize('k1', [0., 4.])
def test_uncoupled_and_free_particle(k1):
    sim = Simulator(config(k_ground=(k1, 9.), k_link=(0.,)),
                    InitialConditions((.12, -.08), (.18, .09)))
    t, y, _ = history(sim, 800, .005)
    x1, v1 = sho(t, .12, .18, np.sqrt(k1))
    x2, v2 = sho(t, -.08, .09, 3.)
    check_error('uncoupled x,v', y[:, :4], np.column_stack((x1, x2, v1, v2)), 2e-8)


def test_undriven_damping():
    sim = Simulator(config(b_ground=(.2, .4), c_link=(.3,)),
                    InitialConditions((.1, 0.), (.01, -.1)))
    _, y, (energy,) = history(sim, 1600, .005, 'E')
    work, heat = y[:, -2:].T
    assert np.all(work == 0.)
    assert np.max(np.diff(energy)) <= 1e-13
    assert np.min(np.diff(heat)) >= -1e-13
    assert heat[-1] > .5*energy[0] > 0
    check_error('undriven Q [J]', heat, energy[0]-energy, 1e-8)


def test_free_free_com_drift():
    sim = Simulator(config(masses=(1., 3.), k_ground=(0., 0.), c_link=(.2,)),
                    InitialConditions((.2, -.1), (-.3, .5)))
    t, _, (xcm, vcm) = history(sim, 1200, .005, 'x_cm', 'v_cm')
    speed = (-.3 + 3*.5)/4
    check_error('free COM position', xcm, (.2 - 3*.1)/4 + speed*t, 5e-12)
    check_error('free COM velocity', vcm, speed, 5e-12)


@pytest.mark.parametrize('method,order', [('rk4', 4), ('euler', 1), ('euler_cromer', 1)])
def test_order_common_grid(method, order):
    coarse_h = .02
    grid = coarse_h*np.arange(101)
    x, v = sho(grid, .1, -.07, 3.)
    errors = []
    for refinement in (1, 2, 4):
        h = coarse_h/refinement
        sim = Simulator(config(), InitialConditions((.1, .1), (-.07, -.07)), h=h, method=method)
        _, y, _ = history(sim, 100*refinement, h)
        errors.append([np.max(np.abs(y[::refinement, col]-exact))
                       for col, exact in [(0, x), (2, v)]])
    errors = np.asarray(errors)
    orders = np.log2(errors[:-1]/errors[1:])
    print(f'{method} h=.02,.01,.005: max errors [x,v]={errors.tolist()}; '
          f'observed orders [x,v]={orders.tolist()}')
    np.testing.assert_allclose(orders, order, atol=.25, rtol=0)
