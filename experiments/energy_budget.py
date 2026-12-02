"""Experiment E: audit the two frozen baseline energy budgets (SI units)."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from oscillator_lab.analysis.modes import normal_modes
from oscillator_lab.headless import load_run, save_preset


BASELINE = Path(__file__).resolve().parents[1] / 'examples/baseline.json'


def exact_baseline(t, driven):
    """Solve for (x1 +/- x2)/2 independently, then return physical x and v."""
    t = t[:, None]
    stiffness = np.array([9., 17.])
    gamma = .1 if driven else 0.
    wd = np.sqrt(stiffness - gamma**2)
    # Both half-sum and half-difference see half the applied force.
    amplitude = .5 / (stiffness - 9 + .6j) if driven else np.zeros(2)
    steady = amplitude * np.exp(3j*t)
    a = .05 - amplitude.real
    b = (gamma*a - (3j*amplitude).real) / wd
    c, s = np.cos(wd*t), np.sin(wd*t)
    transient = np.exp(-gamma*t) * (a*c + b*s)
    pos = steady.real + transient
    vel = (3j*steady).real - gamma*transient + np.exp(-gamma*t)*wd*(b*c - a*s)
    reconstruct = np.array([[1, 1], [1, -1]])
    return pos @ reconstruct, vel @ reconstruct


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(command='.venv/bin/python experiments/energy_budget.py results/headless/energy',
                    sampling='Every RK4 step including both endpoints; no transient removal.',
                    scale='max(E0, max(abs(W)), max(Q)) over the exported run',
                    figures=['energy_budget.png', 'energy_budget.pdf'], runs={})
    fig, axes = plt.subplots(4, 2, sharex=True, figsize=(10, 9), layout='constrained')
    for col, name in enumerate(('conservative', 'forced')):
        sim = load_run(BASELINE, conservative=name == 'conservative')
        save_preset(out / f'{name}.json', sim)
        modes = normal_modes(sim.config)
        rows = []
        for step in range(6001):
            if step:
                sim.step()
            x, v = sim.y[:2], sim.y[2:4]
            o = sim.observables()
            q, dq = modes.project(x, v)
            rows.append([sim.t, *x, *v, o.T, o.V, o.E, *o.local, *o.link,
                         o.P_drive, o.P_loss, o.W, o.Q, sim.E0+o.W-o.Q, o.balance,
                         *q, *dq, *modes.energies(x, v)])
        names = ('t_s x1_m x2_m v1_m_s v2_m_s T_J V_J E_J local1_J local2_J link_J '
                 'P_drive_W P_loss_W W_J Q_J budget_J residual_J q1_sqrtkg_m q2_sqrtkg_m '
                 'dq1_sqrtkg_m_s dq2_sqrtkg_m_s mode1_J mode2_J').split()
        data = dict(zip(names, np.array(rows).T, strict=True))
        t = data['t_s']
        xref, vref = exact_baseline(t, name == 'forced')
        for i in range(2):
            data[f'exact_x{i+1}_m'] = xref[:, i]
            data[f'exact_v{i+1}_m_s'] = vref[:, i]
        scale = max(sim.E0, max(abs(data['W_J'])), max(data['Q_J']))
        data['scaled_residual'] = data['residual_J']/scale
        np.savetxt(out / f'{name}.csv', np.column_stack(list(data.values())),
                   delimiter=',', header=','.join(data), comments='', fmt='%.17g')
        metrics = dict(max_x_error_m=max(np.max(abs(data[f'x{i+1}_m']-xref[:, i])) for i in range(2)),
                       max_v_error_m_s=max(np.max(abs(data[f'v{i+1}_m_s']-vref[:, i])) for i in range(2)),
                       max_abs_residual_J=max(abs(data['residual_J'])), energy_scale_J=scale,
                       max_abs_scaled_residual=max(abs(data['scaled_residual'])),
                       max_modal_sum_error_J=max(abs(data['mode1_J']+data['mode2_J']-data['E_J'])),
                       final_E_J=o.E, final_work_J=o.W, final_loss_J=o.Q)
        manifest['runs'][name] = dict(preset=f'{name}.json', samples=f'{name}.csv',
                                      sample_count=len(t), end_s=t[-1], sample_s=sim.h,
                                      omega_rad_s=modes.omega.tolist(), phi=modes.phi.tolist(), metrics=metrics)
        axes[0, col].set_title(name.capitalize())
        for ax, keys, labels, unit in zip(axes[:, col],
                [('E_J', 'budget_J'), ('W_J', 'Q_J'), ('mode1_J', 'mode2_J'), ('residual_J',)],
                [('Mechanical', 'E0 + W - Q'), ('Drive work', 'Damping loss'),
                 ('Symmetric', 'Antisymmetric'), ('E - E0 - W + Q',)],
                ['Energy (J)', 'Cumulative energy (J)', 'Modal energy (J)', 'Residual (J)']):
            for j, (key, label) in enumerate(zip(keys, labels)):
                ax.plot(t, data[key], '--' if j else '-', label=label)
            ax.set_ylabel(unit)
            ax.legend(fontsize=8)
        axes[-1, col].set_xlabel('Time (s)')
    fig.suptitle('Two-mass baseline energy budget | RK4, h = 0.005 s')
    for file in manifest['figures']:
        fig.savefig(out / file, dpi=160)
    plt.close(fig)
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    run(parser.parse_args().output)
