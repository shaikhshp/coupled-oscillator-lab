"""Generate the fixed-duration conservative two-mass convergence comparison."""

import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use('Agg')
import matplotlib.pyplot as plt

from oscillator_lab.analysis.convergence import compare_convergence
from oscillator_lab.headless import save_preset
from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.simulator import Simulator


def exact(t):
    # Symmetric and antisymmetric displacement coordinates both start at 0.05 m.
    w = np.sqrt(17.)
    u, r = .05*np.cos(3*t), .05*np.cos(w*t)
    du, dr = -.15*np.sin(3*t), -.05*w*np.sin(w*t)
    return np.column_stack((u+r, u-r)), np.column_stack((du+dr, du-dr))


def record_drift(output, config, initial, methods, h):
    steps = round(20 / h)
    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(8, 6), layout='constrained')
    summary = {}
    with (output / 'energy_drift.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(('method', 'h_s', 't_s', 'x1_m', 'x2_m', 'v1_m_s', 'v2_m_s',
                         'W_J', 'Q_J', 'E_J', 'drift_J', 'drift_scaled'))
        for i, (method, ax) in enumerate(zip(methods, axes)):
            sim = Simulator(config, initial, h, method)
            times, relative = [], []
            for step in range(steps + 1):
                y = sim.step() if step else sim.y
                energy = sim.observables().E
                drift = energy - sim.E0
                times.append(sim.t)
                relative.append(drift / sim.E0)
                writer.writerow((method, h, sim.t, *y, energy, drift, relative[-1]))
            summary[method] = dict(final_scaled=relative[-1], max_abs_scaled=max(map(abs, relative)))
            ax.plot(times, relative, color=f'C{i}', label=method.replace('_', '-'))
            ax.legend()
            ax.grid(alpha=.3)
    axes[-1].set_xlabel('Time (s)')
    fig.supylabel('Signed energy drift (E - E0) / E0')
    fig.suptitle(f'Conservative baseline at h = {h} s (independent vertical scales)')
    for ext in ('png', 'pdf'):
        fig.savefig(output / f'energy_drift.{ext}', dpi=180)
    plt.close(fig)
    return dict(raw_csv='energy_drift.csv', h_s=h, sample_dt_s=h, samples_per_method=steps+1,
                sample_window_s=[0, steps*h], methods=methods, drift_scaled='(E-E0)/E0',
                rationale='Preset step resolves the fastest period in about 305 steps; '
                          '20 s covers about 13 fast periods to distinguish growth from oscillation.',
                bookkeeping='No drive or damping: W and Q remain zero for every method.',
                metrics=summary)


def main(output):
    config = SystemConfig([1, 1], [9, 9], [4], [0, 0], [0], [0, 0], [0, 0], 0)
    initial = InitialConditions([.1, 0], [0, 0])
    dt, intervals, strides = .04, 50, (1, 2, 4, 8)
    rows = compare_convergence(config, initial, exact, sample_dt=dt, intervals=intervals,
                               substeps=strides)
    output.mkdir(parents=True, exist_ok=True)
    save_preset(output / 'preset.json', Simulator(config, initial, dt / strides[-1]))
    with (output / 'convergence.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=asdict(rows[0]).keys())
        writer.writeheader()
        writer.writerows(asdict(r) for r in rows)

    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8), layout='constrained')
    methods = list(dict.fromkeys(r.method for r in rows))
    for ax, field, label in zip(axes, ('x_error_m', 'v_error_m_s', 'balance_scaled'),
                                ('Position error (m)', 'Velocity error (m/s)', '|Energy drift| / E0')):
        for method in methods:
            series = [r for r in rows if r.method == method]
            ax.loglog([r.h_s for r in series], [getattr(r, field) for r in series],
                      'o-', label=method.replace('_', '-'))
        ax.set(xlabel='Integration step (s)', ylabel=label)
        ax.grid(True, which='major', alpha=.3)
    axes[0].legend()
    fig.suptitle('Conservative two-mass oscillator: maximum errors over 2 s')
    for ext in ('png', 'pdf'):
        fig.savefig(output / f'convergence.{ext}', dpi=180)
    plt.close(fig)
    metadata = dict(preset='preset.json', reference='exact symmetric/antisymmetric superposition',
                    methods=methods, steps_s=[dt / k for k in strides], sample_dt_s=dt,
                    samples=intervals + 1, sample_window_s=[0, intervals * dt], fit_window=None,
                    norm='maximum absolute over shared sample times and masses', energy_scale_J=.065,
                    status='complete; forward Euler amplifies conservative oscillations')
    metadata['energy_drift'] = record_drift(output, config, initial, methods, dt / strides[-1])
    (output / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output_dir', type=Path)
    main(parser.parse_args().output_dir)
