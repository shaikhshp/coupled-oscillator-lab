"""Audit the published phase artifacts against independent baseline formulas."""

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from oscillator_lab.headless import load_run


OUT = Path(__file__).resolve().parents[1] / 'results/headless/phase'


def test_figure_bundle_and_modes():
    manifest = json.loads((OUT / 'manifest.json').read_text())
    modes = manifest['baseline_modes']
    np.testing.assert_allclose(modes['omega_rad_s'], [3, np.sqrt(17)])
    phi = np.array(modes['phi'])
    np.testing.assert_allclose(phi * np.sign(phi[0]), np.array([[1, 1], [1, -1]]) / np.sqrt(2))
    pairs = [entry['portrait'] for entry in manifest['runs'].values()]
    pairs.extend([manifest['beating_energy'], modes['figures']])
    assert len({p for pair in pairs for p in pair}) == 10
    for png, pdf in pairs:
        with Image.open(OUT / png) as image:
            assert image.format == 'PNG' and image.width >= 1000
            assert image.convert('L').getextrema()[0] < 100
            image.load()
        payload = (OUT / pdf).read_bytes()
        assert payload.startswith(b'%PDF-') and payload.rstrip().endswith(b'%%EOF')


@pytest.mark.parametrize('name,duration', [('beating', 12), ('damped', 30), ('driven', 60)])
def test_record_and_metrics(name, duration):
    run = json.loads((OUT / 'manifest.json').read_text())['runs'][name]
    sim = load_run(OUT / run['config'])
    d = np.genfromtxt(OUT / run['record'], names=True, delimiter=',')
    t = d['t_s']
    assert sim.method == 'rk4' and sim.h == run['sample_s'] == .005
    assert run['duration_s'] == duration and len(t) == run['samples'] == duration * 200 + 1
    np.testing.assert_allclose(t, np.arange(len(t)) * sim.h, atol=1e-10, rtol=0)
    np.testing.assert_array_equal(sim.config.drive_amplitude, [float(name == 'driven'), 0])
    np.testing.assert_array_equal(sim.config.b_ground, [0, 0] if name == 'beating' else [.2, .2])
    x = np.column_stack((d['x1_m'], d['x2_m']))
    v = np.column_stack((d['v1_m_s'], d['v2_m_s']))
    np.testing.assert_array_equal(x[0], sim.initial.x0)
    np.testing.assert_array_equal(v[0], sim.initial.v0)
    np.testing.assert_allclose(d['x_cm_m'], np.average(x, axis=1, weights=sim.config.masses), atol=1e-15)
    np.testing.assert_allclose(d['v_cm_m_s'], np.average(v, axis=1, weights=sim.config.masses), atol=1e-15)
    local = (v**2 + 9*x**2)/2
    link = 2*(x[:, 1]-x[:, 0])**2
    np.testing.assert_allclose(local.T, [d['local1_J'], d['local2_J']])
    np.testing.assert_allclose(link, d['link_J'])
    np.testing.assert_allclose(local.sum(axis=1) + link, d['E_J'])
    balance = d['E_J'] - d['E_J'][0] - d['W_J'] + d['Q_J']
    np.testing.assert_allclose(balance, d['balance_J'], atol=1e-14)
    m = run['metrics']
    assert m['max_abs_balance_J'] == pytest.approx(max(abs(balance)), abs=1e-14)
    assert max(abs(balance)) < 1e-7
    for key, col in [('final_E_J', 'E_J'), ('final_work_J', 'W_J'), ('final_loss_J', 'Q_J')]:
        assert m[key] == d[col][-1]
    if name == 'beating':
        sym, anti = .05*np.cos(3*t), .05*np.cos(np.sqrt(17)*t)
        np.testing.assert_allclose(x.T, [sym+anti, sym-anti], atol=5e-9, rtol=0)
        energies = np.array([d['mode1_J'], d['mode2_J']])
        np.testing.assert_allclose(energies[:, 0], [.0225, .0425])
        drift = np.max(abs(energies - energies[:, :1]))
        assert m['max_modal_drift_J'] == drift < 2e-10
        assert np.max(local[:, 1]) > .044 and np.all(d['Q_J'] == 0)
    elif name == 'damped':
        assert np.all(d['W_J'] == 0) and max(np.diff(d['E_J'])) <= 1e-14
        assert d['E_J'][-1] < .003 * d['E_J'][0]
    else:
        assert d['W_J'][-1] > d['Q_J'][-1] > 0
