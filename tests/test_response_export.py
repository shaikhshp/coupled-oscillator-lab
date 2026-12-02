"""Audit the accepted fit windows using harmonic orthogonality, not least squares."""

import csv
from pathlib import Path

import numpy as np


def test_exported_phasors_against_samples_and_closed_form():
    folder = Path(__file__).resolve().parents[1] / 'results/headless/response'
    samples = np.loadtxt(folder/'fit_windows.csv', delimiter=',', skiprows=1)
    with (folder/'measured.csv').open() as f:
        measured = list(csv.DictReader(f))
    frequencies = np.unique(samples[:, 0])
    assert len(frequencies) == 9 and len(measured) == 27
    for w in frequencies:
        rows = samples[samples[:, 0] == w]
        t, x = rows[:, 1], rows[:, 2:]
        np.testing.assert_allclose(x[:, 2], x[:, :2].mean(axis=1), atol=1e-14)
        np.testing.assert_allclose(np.diff(t), 10*np.pi/(w*len(t)), atol=2e-14)
        phasor = 2*np.mean(x*np.exp(-1j*w*t[:, None]), axis=0)
        d = 13-w*w+.2j*w
        exact = np.array([d, 4, (d+4)/2])/(d*d-16)
        for i, channel in enumerate(('mass1', 'mass2', 'COM')):
            item, = [r for r in measured if float(r['omega_rad_s']) == w and r['channel'] == channel]
            assert item['status'] == 'converged'
            np.testing.assert_allclose(phasor[i], complex(float(item['real_m']), float(item['imag_m'])), atol=1e-13)
            assert abs(phasor[i]-exact[i]) < 1e-6+1e-3*abs(exact[i])
