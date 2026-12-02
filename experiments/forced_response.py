"""Compare damped harmonic theory with independent RK4 measurements from rest."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use('Agg')
import matplotlib.pyplot as plt

from oscillator_lab.analysis.response import harmonic_response
from oscillator_lab.analysis.steady_state import ATOL, RTOL
from oscillator_lab.analysis.sweep import run_frequency_sweep
from oscillator_lab.headless import save_preset
from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.simulator import Simulator


def write_table(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main(output):
    config = SystemConfig([1, 1], [9, 9], [4], [.2, .2], [0], [1, 0], [0, 0], 3)
    h, budget = .005, 300.
    zero = np.sqrt(13.)
    selected = np.array([2., 2.8, 3., 3.3, zero, 3.9, np.sqrt(17.), 4.4, 5.])
    grid = np.union1d(np.linspace(2., 5., 901), selected)
    theory = harmonic_response(config, grid)
    output.mkdir(parents=True, exist_ok=True)
    with (output / 'fit_windows.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['omega_rad_s', 't_s', 'x1_m', 'x2_m', 'com_m'])

        def record(w, times, samples):
            writer.writerows((w, t, *values) for t, values in zip(times, samples))

        points = list(run_frequency_sweep(config, selected, h=h, max_duration=budget, on_window=record))
    # Cramer's rule for the frozen symmetric baseline, independent of matrix assembly.
    d = 13 - grid**2 + .2j*grid
    delta = d*d - 16
    reference = np.column_stack((d/delta, 4/delta, (d+4)/(2*delta)))
    det_error = abs(theory.phasor - reference)
    save_preset(output / 'preset.json', Simulator(config, InitialConditions([0, 0], [0, 0]), h))
    channels = ('mass1', 'mass2', 'COM')
    rows = []
    for i, w in enumerate(grid):
        for j, channel in enumerate(channels):
            z, ref = theory.phasor[i, j], reference[i, j]
            rows.append(dict(omega_rad_s=w, channel=channel, status=theory.status[i],
                             real_m=z.real, imag_m=z.imag, amplitude_m=abs(z),
                             phase_rad=theory.phase[i, j], determinant_real_m=ref.real,
                             determinant_imag_m=ref.imag, determinant_error_m=det_error[i, j],
                             residual_N=theory.residual[i], condition=theory.condition[i]))
    write_table(output / 'theory.csv', rows)

    measured = []
    for p in points:
        i = grid.searchsorted(p.omega)
        window = 5*2*np.pi/p.omega
        # Sweep samples [start, end), after discard and any earlier fit windows.
        end = p.end_time if p.windows else np.nan
        for j, channel in enumerate(channels):
            z, fit = theory.phasor[i, j], p.phasor[j]
            err = abs(fit - z)
            tol = ATOL + RTOL*abs(z)
            amp_err = abs(abs(fit) - abs(z))
            phase_err = (abs(np.angle(fit*z.conjugate())) if min(abs(z), abs(fit)) > ATOL
                         and p.status == 'converged' else np.nan)
            measured.append(dict(omega_rad_s=p.omega, channel=channel, status=p.status,
                                 requested_h_s=h, effective_h_s=p.effective_h,
                                 discarded_s=end-p.windows*window, windows=p.windows,
                                 fit_start_s=end-window, fit_end_exclusive_s=end,
                                 real_m=fit.real, imag_m=fit.imag, amplitude_m=abs(fit),
                                 phase_rad=p.phase[j], residual_rms_m=p.rms[j], condition=p.condition,
                                 complex_error_m=err, mixed_tolerance_m=tol, mixed_ratio=err/tol,
                                 passed=p.status == 'converged' and err <= tol,
                                 amplitude_error_m=amp_err,
                                 relative_amplitude_error=amp_err/abs(z) if abs(z)>ATOL else np.nan,
                                 wrapped_phase_error_rad=phase_err))
    write_table(output / 'measured.csv', measured)

    fig, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True, layout='constrained')
    for j, channel in enumerate(channels):
        fits = [p for p in points if p.status == 'converged']
        for ax, field in zip(axes, ('amplitude', 'phase')):
            values = getattr(theory, field)[:, j].copy()
            if field == 'phase':  # Don't connect across the principal-angle branch cut.
                values[1:][abs(np.diff(values)) > np.pi] = np.nan
            line, = ax.plot(grid, values, label=channel)
            ax.plot([p.omega for p in fits], [getattr(p, field)[j] for p in fits],
                    'o', mfc='none', color=line.get_color())
    axes[0].plot(zero, 0, 'kx', label='Mass 1: ideal undamped zero (not measured)')
    axes[0].legend()
    axes[0].set_ylabel('Peak displacement (m)')
    axes[1].set(xlabel='Drive angular frequency (rad/s)', ylabel='Phase relative to cosine (rad)')
    fig.suptitle('Drive on mass 1: damped theory (lines) and RK4 fits (circles)')
    for ext in ('png', 'pdf'):
        fig.savefig(output / f'response.{ext}', dpi=180)
    plt.close(fig)

    metrics = {}
    for key in ('complex_error_m', 'mixed_ratio', 'amplitude_error_m', 'relative_amplitude_error',
                'wrapped_phase_error_rad', 'residual_rms_m'):
        metrics['max_'+key] = max((r[key] for r in measured if np.isfinite(r[key])), default=None)
    det_limit = 1e-12
    metrics['max_determinant_error_m'] = float(det_error.max()) if np.isfinite(det_error).all() else None
    passed = (np.all(theory.status == 'ok') and np.all(det_error <= det_limit)
              and len(points) == len(selected) and all(r['passed'] for r in measured))
    manifest = dict(status='pass' if passed else 'fail', metrics=metrics,
                    files=['preset.json', 'theory.csv', 'measured.csv', 'fit_windows.csv', 'response.png', 'response.pdf'],
                    theory_points=len(grid), theory_statuses=dict(Counter(theory.status)),
                    measured_omega_rad_s=selected.tolist(), sweep_statuses=dict(Counter(p.status for p in points)),
                    requested_h_s=h, max_duration_s=budget, integrator='rk4',
                    fit_window='5 complete periods, sampled every effective_h_s; end exclusive',
                    atol_m=ATOL, rtol=RTOL, determinant_atol_m=det_limit,
                    ideal_undamped=dict(omega_rad_s=zero, mass1_amplitude_m=0, phase_rad=None,
                                       status='analytical only; not measured'))
    text = json.dumps(manifest, indent=2, allow_nan=False)
    (output / 'manifest.json').write_text(text + '\n')
    print(text)
    return bool(passed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output_dir', type=Path)
    raise SystemExit(0 if main(parser.parse_args().output_dir) else 1)
