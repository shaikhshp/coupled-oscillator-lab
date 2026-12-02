"""Compare production fixed-step solvers on one shared observation grid."""

from dataclasses import dataclass

import numpy as np

from ..physics.simulator import Simulator


@dataclass(frozen=True)
class ConvergenceRow:
    method: str
    h_s: float
    x_error_m: float
    v_error_m_s: float
    balance_error_J: float
    balance_scaled: float
    x_order: float | None
    v_order: float | None
    balance_order: float | None


def compare_convergence(config, initial, exact, *, sample_dt, intervals,
                        substeps=(1, 2, 4), energy_scale_J=None):
    """Compare against exact(t_seconds) -> (x_m, v_m_s), each (intervals+1, N).

    Use increasing integer substep counts per observation interval. Errors are
    maxima over shared times (including both endpoints) and mass indices.
    Scale max |E-E0-W+Q| by initial energy unless a positive scale is supplied.
    Undefined orders (first level or zero error) are None.
    """
    substeps = tuple(substeps)
    counts = (intervals, *substeps)
    if (len(substeps) < 2 or any(type(k) is bool or not isinstance(k, (int, np.integer))
                                or k < 1 for k in counts)
            or any(b <= a for a, b in zip(substeps, substeps[1:]))):
        raise ValueError('Use positive integer intervals and increasing substep counts')
    if not np.isfinite(sample_dt) or sample_dt <= 0:
        raise ValueError('sample_dt must be finite and positive')
    t = sample_dt * np.arange(intervals + 1)
    x, v = map(np.asarray, exact(t))
    for ref in (x, v):
        if ref.shape != (t.size, config.n) or np.iscomplexobj(ref) or not np.isfinite(ref).all():
            raise ValueError('Expected real, finite exact trajectories shaped (times, masses)')

    rows = []
    for method in ('euler', 'euler_cromer', 'rk4'):
        previous = None
        for stride in substeps:
            h = sample_dt / stride
            sim = Simulator(config, initial, h, method)
            scale = sim.E0 if energy_scale_J is None else energy_scale_J
            if not np.isfinite(scale) or scale <= 0:
                raise ValueError('Provide a positive finite energy_scale_J')
            errors = np.zeros(3)
            for i in range(t.size):
                if i:
                    for _ in range(stride):
                        sim.step()
                y = sim.y
                errors = np.maximum(errors, [np.max(abs(y[:config.n] - x[i])),
                                             np.max(abs(y[config.n:-2] - v[i])),
                                             abs(sim.observables().balance)])
            orders = [None] * 3 if previous is None else [
                np.log(a / b) / np.log(prev_h / h) if a > 0 and b > 0 else None
                for a, b in zip(previous, errors)]
            rows.append(ConvergenceRow(method, h, *errors, errors[2] / scale, *orders))
            previous, prev_h = errors, h
    return rows
