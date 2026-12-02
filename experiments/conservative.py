"""Reproduce the conservative experiments in docs/physics_notes.tex (SI units)."""

import argparse
import csv
import json
import platform
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import scipy

from oscillator_lab.analysis.modes import normal_modes
from oscillator_lab.headless import save_preset
from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.simulator import Simulator


H, STRIDE = .005, 4
A, K = .1, 9.
# Explicit end times: at least one recurrence, no search for an infinite beat.
SWEEP = [(0, 8), (.5, 42), (1, 22), (2, 12), (4, 12), (8, 8)]


def sample(config, initial, seconds):
    sim = Simulator(config, initial, H, 'rk4')
    samples = [[sim.t, *sim.y]]
    for _ in range(round(seconds / (H * STRIDE))):
        for _ in range(STRIDE):
            sim.step()
        samples.append([sim.t, *sim.y])
    data = np.asarray(samples)
    return data[:, 0], data[:, 1:3], data[:, 3:5]


def frequency(t, y):
    i = np.flatnonzero((y[:-1] < 0) & (y[1:] >= 0))
    if len(i) < 2:
        raise ValueError('Need two rising zero crossings')
    crossings = t[i] - y[i] * np.diff(t)[i] / np.diff(y)[i]
    return 2 * np.pi / np.mean(np.diff(crossings))


def measure(t, x, v, coupled):
    u, w = x.sum(axis=1), x[:, 0] - x[:, 1]
    ws, wa = frequency(t, u), frequency(t, w)
    if not coupled:
        return ws, wa, None, None
    # Reconstruct phase from position and quadrature velocity, not eigenvalues.
    ps = np.unwrap(np.arctan2(-v.sum(axis=1) / ws, u))
    pa = np.unwrap(np.arctan2((v[:, 1] - v[:, 0]) / wa, w))
    slip = pa - ps
    if not np.all(np.diff(slip) > 0) or slip[-1] < 2 * np.pi:
        raise ValueError('Record does not resolve a full monotone phase slip')
    exchange, beat = np.interp([np.pi, 2 * np.pi], slip, t)
    return ws, wa, exchange, beat


def energies(x, v, k, kc):
    local = (v**2 + k * x**2) / 2  # both masses 1 kg
    link = kc * (x[:, 1] - x[:, 0])**2 / 2
    return local[:, 0], local[:, 1], link, local.sum(axis=1) + link


def write_columns(path, columns):
    np.savetxt(path, np.column_stack(list(columns.values())), delimiter=',',
               header=','.join(columns), comments='', fmt='%.12g')


def save(fig, out, name):
    fig.tight_layout()
    fig.savefig(out / f'{name}.png', dpi=160)
    fig.savefig(out / f'{name}.pdf', metadata={'CreationDate': None})
    plt.close(fig)


def beat_figure(out, name, kc, t, x, reference, energy, exact_energy, delta):
    fig, axes = plt.subplots(2, 1, sharex=True, figsize=(8, 5.5))
    for j in range(2):
        color = f'C{j}'
        axes[0].plot(t, reference[:, j], color=color, label=f'x{j+1} exact')
        axes[0].plot(t[::11], x[::11, j], '.', color=color, ms=3,
                     label=f'x{j+1} RK4')
        axes[1].plot(t, exact_energy[j], color=color, label=f'local {j+1} exact')
        axes[1].plot(t[::11], energy[j][::11], '.', color=color, ms=3)
        if kc == .5:
            modulation = (np.cos, np.sin)[j](delta*t/2)
            axes[0].plot(t, A*abs(modulation), '--', color=color, lw=1)
            axes[1].plot(t, K*A**2/2*modulation**2, '--', color=color,
                         label=f'weak approx. {j+1}')
    axes[1].plot(t, energy[2], color='C2', label='link RK4')
    axes[1].plot(t, energy[3], color='k', label='total RK4')
    axes[0].set(title=f'One displaced mass: coupling {kc:g} N/m', ylabel='Displacement (m)')
    axes[1].set(xlabel='Time (s)', ylabel='Energy (J)')
    for axis in axes:
        axis.legend(ncol=3, fontsize=8, loc='upper right')
    save(fig, out, name)


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(command='.venv/bin/python experiments/conservative.py results/headless/conservative',
                    python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                    matplotlib=matplotlib.__version__, solver='rk4', h_s=H, sample_s=H*STRIDE,
                    masses_kg=[1, 1], all_damping_drive_and_phases=0, runs={},
                    method='Full record, no transient removal. Frequencies use linearly interpolated rising zero crossings of x1+x2 and x1-x2. Beat times are first pi and 2pi crossings of their unwrapped relative phase from position and velocity scaled by measured frequencies. Finite sampling and RK4 phase error limit precision. This assumes symmetric masses/springs, equal initial modal displacement and zero velocity. At zero coupling no exchange occurs (empty period); eigenvectors there are not unique. Local energies exclude the link. Envelope exchange is not complete energy transfer; dashed energy curves in slow_envelope neglect link energy and envelope derivatives.')
    sweep = []
    fig, axes = plt.subplots(3, 1, figsize=(7, 7), sharex=True)
    cases = [(f'kc_{kc:g}', kc, K, [A, 0], [0, 0], sec) for kc, sec in SWEEP]
    cases += [('symmetric', 4, K, [A, A], [0, 0], 8),
              ('antisymmetric', 4, K, [A, -A], [0, 0], 8),
              ('free_free', 4, 0, [A, 0], [.05, -.01], 8)]
    for name, kc, k, x0, v0, sec in cases:
        config = SystemConfig([1, 1], [k, k], [kc], [0, 0], [0], [0, 0], [0, 0], 0)
        modes = normal_modes(config)
        initial = InitialConditions(x0, v0)
        save_preset(out / f'{name}.json', Simulator(config, initial, H))
        t, x, v = sample(config, initial, sec)
        ws, wa = np.sqrt(k), np.sqrt(k + 2*kc)
        # Solve independent COM and half-difference equations, including rigid drift.
        u0, w0 = sum(x0)/2, (x0[0]-x0[1])/2
        du0, dw0 = sum(v0)/2, (v0[0]-v0[1])/2
        u = u0*np.cos(ws*t) + du0*(np.sin(ws*t)/ws if ws else t)
        w = w0*np.cos(wa*t) + dw0*np.sin(wa*t)/wa
        du = -ws*u0*np.sin(ws*t) + du0*np.cos(ws*t)
        dw = -wa*w0*np.sin(wa*t) + dw0*np.cos(wa*t)
        ref, vel = np.column_stack((u+w, u-w)), np.column_stack((du+dw, du-dw))
        energy, exact_energy = energies(x, v, k, kc), energies(ref, vel, k, kc)
        q, qdot = x @ modes.projection.T, v @ modes.projection.T
        em = (qdot**2 + (q*modes.omega)**2)/2
        cols = dict(t_s=t, x1_m=x[:, 0], x2_m=x[:, 1], v1_m_s=v[:, 0], v2_m_s=v[:, 1],
                    exact_x1_m=ref[:, 0], exact_x2_m=ref[:, 1], exact_v1_m_s=vel[:, 0],
                    exact_v2_m_s=vel[:, 1], com_m=x.mean(axis=1), com_v_m_s=v.mean(axis=1),
                    exact_com_m=u, q1_sqrtkg_m=q[:, 0], q2_sqrtkg_m=q[:, 1],
                    mode1_J=em[:, 0], mode2_J=em[:, 1])
        for label, measured, exact in zip(('local1_J', 'local2_J', 'link_J', 'total_J'), energy, exact_energy):
            cols[label], cols['exact_'+label] = measured, exact
        if name.startswith('kc_'):
            for j, envelope in enumerate((np.cos, np.sin), start=1):
                amplitude = A*abs(envelope((wa-ws)*t/2))
                cols[f'envelope{j}_m'] = amplitude
                if kc == .5:
                    cols[f'weak_local{j}_J'] = K*amplitude**2/2
        write_columns(out / f'{name}.csv', cols)
        settings = dict(kc_N_m=kc, each_ground_N_m=k, x0_m=x0, v0_m_s=v0, end_s=sec,
                        eigen_omega_rad_s=modes.omega.tolist(), phi_columns=modes.phi.tolist(),
                        max_x_error_m=np.max(abs(x-ref)), max_v_error_m_s=np.max(abs(v-vel)),
                        max_com_error_m=np.max(abs(x.mean(axis=1)-u)),
                        max_relative_energy_drift=np.max(abs(energy[3]/energy[3][0]-1)),
                        modal_initial_J=em[0].tolist(), status='completed')
        manifest['runs'][name] = settings
        if name.startswith('kc_'):
            ms, ma, exchange, beat = measure(t, x, v, bool(kc))
            sweep.append(dict(kc_N_m=kc, ws_exact=ws, wa_exact=wa, ws_measured=ms, wa_measured=ma,
                              exchange_exact_s=np.pi/(wa-ws) if kc else None, exchange_measured_s=exchange,
                              beat_exact_s=2*np.pi/(wa-ws) if kc else None, beat_measured_s=beat))
            if kc in (.5, 4):
                beat_figure(out, 'baseline' if kc == 4 else 'slow_envelope', kc, t, x, ref,
                            energy, exact_energy, wa-ws)
        else:
            ax = axes[['symmetric', 'antisymmetric', 'free_free'].index(name)]
            for j in range(2):
                ax.plot(t, x[:, j], ('-', '--')[j], label=f'x{j+1}')
            ax.plot(t[::8], x.mean(axis=1)[::8], 'k.', ms=2, label='COM')
            ax.set(title=name.replace('_', ' '), ylabel='Position (m)')
            ax.legend(ncol=3)
    axes[-1].set_xlabel('Time (s)')
    save(fig, out, 'modes_com')
    with (out / 'coupling_sweep.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, sweep[0].keys())
        writer.writeheader()
        writer.writerows(sweep)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for ax, key, label in [(axes[0], 'ws', 'in phase'), (axes[0], 'wa', 'opposite'),
                           (axes[1], 'beat', 'beat')]:
        suffix = '_s' if key == 'beat' else ''
        for kind, style in [('exact', '-'), ('measured', 'o')]:
            ax.plot([r['kc_N_m'] for r in sweep], [r[f'{key}_{kind}{suffix}'] for r in sweep],
                    style, label=f'{label} {kind}', fillstyle='none')
        ax.set_xlabel('Coupling (N/m)')
        ax.legend()
    axes[0].set_ylabel('Angular frequency (rad/s)')
    axes[1].set_ylabel('Envelope recurrence (s)')
    save(fig, out, 'coupling_sweep')
    manifest['figures'] = dict(baseline=['kc_4'], slow_envelope=['kc_0.5'],
                               coupling_sweep=[c[0] for c in cases[:-3]], modes_com=[c[0] for c in cases[-3:]])
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    run(parser.parse_args().output)
