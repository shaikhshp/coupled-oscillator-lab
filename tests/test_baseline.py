import json
from pathlib import Path

import numpy as np

from oscillator_lab.analysis.modes import normal_modes
from oscillator_lab.headless import load_run, main, save_preset
from oscillator_lab.physics.matrices import make_matrices


PRESET = Path(__file__).resolve().parents[1] / 'examples/baseline.json'


def test_preset_reproduces_run(tmp_path):
    sim = load_run(PRESET)
    m, c, k = make_matrices(sim.config)
    np.testing.assert_equal(m, np.eye(2))
    np.testing.assert_equal(c, .2*np.eye(2))
    np.testing.assert_equal(k, [[13, -4], [-4, 13]])
    first = sim.step()
    path = tmp_path / 'saved.json'
    save_preset(path, sim)
    assert json.loads(path.read_text()) == json.loads(PRESET.read_text())
    np.testing.assert_equal(load_run(path).step(), first)
    sim.reset()
    np.testing.assert_equal(sim.step(), first)


def test_energy_partitions_and_csv(tmp_path):
    sim = load_run(PRESET, conservative=True)
    modes = normal_modes(sim.config)
    np.testing.assert_allclose(modes.omega, [3, np.sqrt(17)])
    np.testing.assert_allclose(modes.energies(sim.y[:2], sim.y[2:4]), [.0225, .0425])
    np.testing.assert_allclose(sim.observables().local, [.045, 0])
    np.testing.assert_allclose(sim.observables().link, [.02])
    path = tmp_path / 'trace.csv'
    main([str(PRESET), str(path), '--steps', '2', '--conservative'])
    trace = np.genfromtxt(path, delimiter=',', names=True)
    np.testing.assert_equal(trace['t_s'], [0, .005, .01])
    np.testing.assert_allclose(trace['E_J'], .065, rtol=1e-10)
