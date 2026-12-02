"""Audit the published rows without importing the experiment or simulator."""

from pathlib import Path

import numpy as np
import pytest
from numpy.testing import assert_allclose
from scipy.integrate import solve_ivp


OUT = Path(__file__).resolve().parents[1] / 'results/headless/energy'


@pytest.mark.parametrize('name,drive,b', [('conservative', 0, 0), ('forced', 1, .2)])
def test_energy_export(name, drive, b):
    d = np.genfromtxt(OUT / f'{name}.csv', delimiter=',', names=True)
    t = d['t_s']
    assert_allclose(t, np.arange(6001)*.005, atol=1e-14, rtol=0)

    # Direct Newton equations, no eigenvectors, production RHS or RK4 stages.
    def rhs(time, state):
        x, y, u, v, _, _ = state
        force = drive*np.cos(3*time)
        spring = 4*(y-x)
        return [u, v, force-9*x+spring-b*u, -9*y-spring-b*v,
                force*u, b*(u*u+v*v)]

    ref = solve_ivp(rhs, (0, 30), [.1, 0, 0, 0, 0, 0], method='DOP853',
                    rtol=2e-13, atol=2e-15, t_eval=t)
    assert ref.success
    keys = ['x1_m', 'x2_m', 'v1_m_s', 'v2_m_s', 'W_J', 'Q_J']
    for key, expected in zip(keys, ref.y):
        assert_allclose(d[key], expected, atol=8e-8, rtol=0)
        if key in keys[:4]:
            assert_allclose(d['exact_'+key], expected, atol=5e-12, rtol=0)

    x, y, u, v, work, loss = (d[k] for k in keys)
    kinetic = (u*u+v*v)/2
    link = 2*(x-y)**2
    potential = 4.5*(x*x+y*y)+link
    energy = kinetic+potential
    expected = dict(T_J=kinetic, V_J=potential, E_J=energy, link_J=link,
                    local1_J=.5*u*u+4.5*x*x, local2_J=.5*v*v+4.5*y*y,
                    budget_J=.065+work-loss, residual_J=energy-.065-work+loss,
                    P_drive_W=drive*u*np.cos(3*t), P_loss_W=2*b*kinetic)
    expected['scaled_residual'] = expected['residual_J']/max(.065, max(abs(work)), max(loss))
    for i, sign, stiffness in [(1, 1, 9), (2, -1, 17)]:
        q, dq = (x+sign*y)/np.sqrt(2), (u+sign*v)/np.sqrt(2)
        expected[f'q{i}_sqrtkg_m'] = q
        expected[f'dq{i}_sqrtkg_m_s'] = dq
        expected[f'mode{i}_J'] = (stiffness*q*q+dq*dq)/2
    for key, values in expected.items():
        assert_allclose(d[key], values, atol=1e-14, rtol=2e-14, err_msg=key)
    assert np.all(np.diff(loss) >= 0)
    if not drive:
        assert np.all(work == 0) and np.all(loss == 0)
        for key, value in [('E_J', .065), ('mode1_J', .0225), ('mode2_J', .0425)]:
            assert_allclose(d[key], value, atol=5e-10, rtol=0)
