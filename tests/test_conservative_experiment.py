"""Check the published records independently of the experiment's analysis code."""
import csv
from pathlib import Path

import numpy as np
import pytest


DATA = Path(__file__).resolve().parents[1] / 'results/headless/conservative'


def record(name):
    return np.genfromtxt(DATA / f'{name}.csv', names=True, delimiter=',')


@pytest.mark.parametrize('name,kc', [('kc_4', 4), ('kc_0.5', .5)])
def test_localized_release(name, kc):
    r = record(name)
    t = r['t_s']
    wa = np.sqrt(9 + 2*kc)
    carrier, modulation = (wa+3)*t/2, (wa-3)*t/2
    np.testing.assert_allclose(r['x1_m'], .1*np.cos(carrier)*np.cos(modulation), atol=1e-8)
    np.testing.assert_allclose(r['x2_m'], .1*np.sin(carrier)*np.sin(modulation), atol=1e-8)
    for i in (1, 2):
        local = .5*r[f'v{i}_m_s']**2 + 4.5*r[f'x{i}_m']**2
        np.testing.assert_allclose(r[f'local{i}_J'], local, atol=1e-12)
    total = r['local1_J'] + r['local2_J'] + .5*kc*(r['x1_m']-r['x2_m'])**2
    np.testing.assert_allclose(total, .005*(9+kc), rtol=1e-7)
    np.testing.assert_allclose(r['mode1_J'], .0225, rtol=1e-7)
    np.testing.assert_allclose(r['mode2_J'], .0025*(9+2*kc), rtol=1e-7)


def test_frequency_and_recurrence_records():
    with (DATA / 'coupling_sweep.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert [float(r['kc_N_m']) for r in rows] == [0, .5, 1, 2, 4, 8]
    for row in rows:
        kc = float(row['kc_N_m'])
        wa = np.sqrt(9+2*kc)
        assert float(row['ws_measured']) == pytest.approx(3, abs=2e-6)
        assert float(row['wa_measured']) == pytest.approx(wa, abs=2e-6)
        if kc:
            assert float(row['beat_measured_s']) == pytest.approx(2*np.pi/(wa-3), abs=2e-6)
            assert float(row['exchange_measured_s']) == pytest.approx(np.pi/(wa-3), abs=2e-6)
        else:
            assert not row['beat_measured_s'] and not row['exchange_measured_s']
            np.testing.assert_array_equal(record('kc_0')['x2_m'], 0)


def test_collective_motion():
    r = record('free_free')
    np.testing.assert_allclose(r['com_m'], .05+.02*r['t_s'], atol=1e-12)
    np.testing.assert_allclose(r['com_v_m_s'], .02, atol=1e-12)
    np.testing.assert_allclose(record('antisymmetric')['com_m'], 0, atol=1e-12)
    r = record('symmetric')
    np.testing.assert_allclose(r['com_m'], .1*np.cos(3*r['t_s']), atol=2e-9)
