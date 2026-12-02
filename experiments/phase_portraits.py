"""Generate baseline phase portraits, mode shapes and beating energy partitions."""

import argparse
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
from matplotlib.figure import Figure

from oscillator_lab.analysis.modes import normal_modes
from oscillator_lab.headless import load_run, save_preset
from oscillator_lab.physics.simulator import Simulator


BASELINE = Path(__file__).resolve().parents[1] / 'examples/baseline.json'
COLUMNS = ('t_s x1_m x2_m v1_m_s v2_m_s x_cm_m v_cm_m_s E_J W_J Q_J balance_J '
           'local1_J local2_J link_J mode1_J mode2_J').split()


def save_pair(fig, out, stem):
    files = [f'{stem}.{ext}' for ext in ('png', 'pdf')]
    for file in files:
        fig.savefig(out / file, dpi=180)
    return files


def portrait(d, title):
    fig = Figure(figsize=(10, 3.5), layout='constrained')
    axes = fig.subplots(1, 3, sharex=True, sharey=True)
    for ax, key, label in zip(axes, ('1', '2', '_cm'), ('Mass 1', 'Mass 2', 'Mass-weighted COM')):
        x, v = d[f'x{key}_m'], d[f'v{key}_m_s']
        ax.plot(x, v, lw=.85, color='#326782')
        ax.scatter(x[0], v[0], color='#222222', s=20, zorder=3)
        # A short forward arc, at the same physical time on every panel.
        i, j = np.searchsorted(d['t_s'], [.3, .42])
        ax.annotate('', (x[j], v[j]), (x[i], v[i]),
                    arrowprops=dict(arrowstyle='-|>', color='#bc482c', mutation_scale=17))
        ax.set(title=label, xlabel='Displacement (m)')
        ax.grid(alpha=.2)
    axes[0].set_ylabel('Velocity (m/s)')
    fig.suptitle(f'{title} | 0 to {d["t_s"][-1]:g} s\nDot: initial state   /   Arrow: increasing time')
    return fig


def run(output_dir):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(methods=dict(
        sampling='Simulator RK4, including initial state and every step; no filtering or transient removal.',
        portrait='Mass displacement versus velocity; COM uses sum(m_i * value_i) / sum(m_i).',
        balance='Maximum absolute E-E(0)-W+Q over all samples; work and loss integrated at RK stages.',
        partition='Local = kinetic + grounded spring; link = k_link*(x2-x1)^2/2, counted once.',
        modes='Undamped generalized eigh(K,M); columns of Phi are mass-normalized without display rescaling. '
              'E_j = (dq_j^2 + omega_j^2*q_j^2)/2 using projections by Phi.T M.',
        modal_drift='Maximum absolute deviation from initial energy over all samples and modes.'), runs={})
    for name, title, duration in [('beating', 'Conservative beating', 12),
                                  ('damped', 'Damped, undriven decay', 30),
                                  ('driven', 'Damped motion with harmonic drive', 60)]:
        sim = load_run(BASELINE, conservative=name == 'beating')
        if name == 'damped':
            sim = Simulator(replace(sim.config, drive_amplitude=np.zeros(2)), sim.initial, sim.h, sim.method)
        modes = normal_modes(sim.config)
        save_preset(out / f'{name}.json', sim)
        rows = []
        for step in range(round(duration / sim.h) + 1):
            if step:
                sim.step()
            o = sim.observables()
            x, v = sim.y[:2], sim.y[2:4]
            rows.append((sim.t, *x, *v, o.x_cm, o.v_cm, o.E, o.W, o.Q, o.balance,
                         *o.local, *o.link, *modes.energies(x, v)))
        data = np.asarray(rows)
        np.savetxt(out / f'{name}.csv', data, header=','.join(COLUMNS), delimiter=',', comments='', fmt='%.17g')
        d = dict(zip(COLUMNS, data.T, strict=True))
        metrics = dict(final_E_J=o.E, final_work_J=o.W, final_loss_J=o.Q,
                       max_abs_balance_J=np.max(abs(d['balance_J'])))
        manifest['runs'][name] = dict(config=f'{name}.json', record=f'{name}.csv', samples=len(rows),
                                      sample_s=sim.h, duration_s=duration, metrics=metrics,
                                      portrait=save_pair(portrait(d, title), out, f'phase_{name}'))
        if name != 'beating':
            continue
        metrics['max_modal_drift_J'] = max(np.max(abs(d[k]-d[k][0])) for k in ('mode1_J', 'mode2_J'))
        fig = Figure(figsize=(8, 5.5), layout='constrained')
        axes = fig.subplots(2, sharex=True, sharey=True)
        for ax, subtitle, series in zip(axes, ('Local energies exchange; the shared spring stores energy',
                                               'Modal energies remain constant'),
                [(('local1_J', 'Mass 1'), ('local2_J', 'Mass 2'), ('link_J', 'Link spring')),
                 (('mode1_J', 'Symmetric'), ('mode2_J', 'Antisymmetric'))]):
            for key, label in series:
                ax.plot(d['t_s'], d[key], label=label)
            ax.plot(d['t_s'], d['E_J'], 'k--', lw=1, label='Total')
            ax.set(title=subtitle, ylabel='Energy (J)', ylim=(0, 1.3*sim.E0))
            ax.legend(loc='upper center', ncol=4)
        axes[-1].set_xlabel('Time (s)')
        manifest['beating_energy'] = save_pair(fig, out, 'beating_energy')
        fig = Figure(figsize=(7, 3.6), layout='constrained')
        for j, ax in enumerate(fig.subplots(1, 2, sharey=True)):
            ax.bar([1, 2], modes.phi[:, j], color=['#326782', '#bc482c'])
            ax.axhline(0, lw=.8, color='black')
            ax.set(xticks=[1, 2], xlabel='Mass index', ylim=(-1, 1),
                   title=f'Mode {j+1}: {modes.omega[j]:.5g} rad/s ({modes.omega[j]/(2*np.pi):.4f} Hz)')
            if j == 0:
                ax.set_ylabel(r'Shape component (kg$^{-1/2}$)')
        fig.suptitle(r'Baseline normal modes: $\Phi^T M \Phi = I$')
        manifest['baseline_modes'] = dict(config='beating.json', phi=modes.phi.tolist(),
                                          omega_rad_s=modes.omega.tolist(), figures=save_pair(fig, out, 'baseline_modes'))
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output_dir', type=Path)
    run(parser.parse_args().output_dir)
