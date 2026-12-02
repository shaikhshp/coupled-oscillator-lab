"""Audit the released experiment F measurements without importing its solvers."""

import json
from pathlib import Path

import numpy as np
import pytest


OUTPUT = Path(__file__).resolve().parents[1] / 'results/headless/convergence'


@pytest.fixture(scope='module')
def records():
    return np.genfromtxt(OUTPUT / 'energy_drift.csv', delimiter=',', names=True,
                         dtype=None, encoding='utf-8')


@pytest.mark.parametrize('method', ['euler', 'euler_cromer', 'rk4'])
def test_recorded_drift(records, method):
    data = records[records['method'] == method]
    h = .005
    np.testing.assert_array_equal(data['t_s'], h * np.arange(4001))
    assert np.all(data['h_s'] == h)
    state = np.column_stack([data[k] for k in ('x1_m', 'x2_m', 'v1_m_s', 'v2_m_s')])
    np.testing.assert_array_equal(state[0], [.1, 0, 0, 0])

    # Linear amplification matrices for one step of the conservative baseline.
    k = np.array([[13, -4], [-4, 13]])
    z = h * np.block([[np.zeros((2, 2)), np.eye(2)], [-k, np.zeros((2, 2))]])
    advance = np.eye(4) + z
    if method == 'euler_cromer':
        advance[:2, :2] -= h**2 * k
    elif method == 'rk4':
        advance += z@z/2 + z@z@z/6 + z@z@z@z/24
    np.testing.assert_allclose(state[1:], state[:-1] @ advance.T, rtol=0, atol=5e-16)

    x1, x2, v1, v2 = state.T
    energy = (v1**2 + v2**2 + 9*(x1**2 + x2**2) + 4*(x2-x1)**2) / 2
    drift = (energy - .065) / .065
    assert np.all(data['W_J'] == 0) and np.all(data['Q_J'] == 0)
    for field, expected in [('E_J', energy), ('drift_J', energy-.065), ('drift_scaled', drift)]:
        np.testing.assert_allclose(data[field], expected, rtol=0, atol=3e-15)
    if method == 'euler':
        assert np.all(np.diff(drift) > 0) and drift[-1] > 1
    elif method == 'euler_cromer':
        assert -.01 < drift.min() < 0 < drift.max() < .01
    else:
        assert -1e-8 < drift[-1] < 0 and np.all(np.diff(drift) < 0)

    meta = json.loads((OUTPUT / 'metadata.json').read_text())['energy_drift']
    assert meta['samples_per_method'] == len(data)
    assert meta['metrics'][method] == pytest.approx(dict(final_scaled=drift[-1],
                                                        max_abs_scaled=max(abs(drift))), abs=3e-15)

    # At the shared h the short study uses every eighth raw evaluation up to 2 s.
    short = data[:401:8]
    t = short['t_s']
    w = np.sqrt(17)
    u, r = .05*np.cos(3*t), .05*np.cos(w*t)
    du, dr = -.15*np.sin(3*t), -.05*w*np.sin(w*t)
    table = np.genfromtxt(OUTPUT / 'convergence.csv', delimiter=',', names=True,
                          dtype=None, encoding='utf-8')
    row, = table[(table['method'] == method) & (table['h_s'] == h)]
    for field, errors in [('x_error_m', [short['x1_m']-(u+r), short['x2_m']-(u-r)]),
                          ('v_error_m_s', [short['v1_m_s']-(du+dr), short['v2_m_s']-(du-dr)]),
                          ('balance_scaled', drift[:401:8])]:
        assert row[field] == pytest.approx(np.max(np.abs(errors)), abs=3e-15)
