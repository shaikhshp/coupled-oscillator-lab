"""Particular forced displacement, not a prediction of transient decay."""

from dataclasses import dataclass

import numpy as np

from ..physics.config import SystemConfig, _vector
from ..physics.matrices import make_matrices


@dataclass(frozen=True)
class ResponseResult:
    omega: np.ndarray
    phasor: np.ndarray
    amplitude: np.ndarray
    phase: np.ndarray
    status: np.ndarray
    condition: np.ndarray
    residual: np.ndarray


def harmonic_response(config: SystemConfig, omega_grid) -> ResponseResult:
    """Evaluate a nonnegative angular-frequency grid (rad/s), in input order.

    Rows are frequencies; displacement columns are masses followed by COM.
    Phasors (m) use Re(X exp(+i omega t)), with peak amplitudes (m) and
    cosine-referenced phases (rad). Phase is NaN at DC or below a relative
    roundoff floor (32 N eps times the largest amplitude in the row).

    Per-row statuses: 'ok' (unique harmonic solution), 'static' (unique
    equilibrium under Re(F)), 'zero_drive' (zero particular response takes
    precedence, even at poles), 'static_nonunique' (balanced free components),
    'static_incompatible' (unbalanced free component), 'singular' (numerical
    harmonic pole), 'ill_conditioned' (unreliable solve), or 'unsafe'
    (unrepresentable arithmetic). These exceptional statuses
    mask all displacement channels and the residual with NaN.

    Condition is the dimensionless 2-norm condition number (inf at numerical
    singularities); residual is max(abs(D @ X - F)) in N. Rank and reliability
    screening also account for cancellation between stiffness and inertia.
    """
    omega = _vector(omega_grid, 'omega_grid').copy()
    if np.any(omega < 0):
        raise ValueError('omega_grid must be nonnegative')
    mass, damping, stiffness = make_matrices(config)
    force = config.drive_amplitude * np.exp(1j * config.drive_phase)
    weights = config.masses / config.masses.max()
    weights /= weights.sum()
    tol = 32 * config.n * np.finfo(float).eps
    phasor = np.full((omega.size, config.n + 1), complex(np.nan, np.nan))
    status = np.empty(omega.size, dtype='U20')
    condition = np.empty(omega.size)
    residual = np.full(omega.size, np.nan)
    k_norm = np.linalg.norm(stiffness, np.inf)
    c_norm = np.linalg.norm(damping, np.inf)

    for i, w in enumerate(omega):
        with np.errstate(over='ignore', invalid='ignore'):
            d = stiffness - w * (mass * w) + 1j * w * damping
        if not np.isfinite(d).all():
            status[i], condition[i] = 'unsafe', np.nan
            continue
        largest, smallest = np.linalg.svd(d, compute_uv=False)[[0, -1]]
        scale = max(largest, k_norm, w * (config.masses.max() * w), w * c_norm)
        deficient = smallest <= tol * scale
        condition[i] = np.inf if deficient else largest / smallest
        rhs = force.real if w == 0 else force
        if not np.any(rhs):
            status[i], phasor[i], residual[i] = 'zero_drive', 0, 0
            continue
        if w == 0 and deficient:
            # Each disconnected, unanchored component has one translation mode.
            components = np.split(np.arange(config.n), np.flatnonzero(config.k_link == 0) + 1)
            free = [idx for idx in components if not config.k_ground[idx].any()]
            if free:
                balanced = all(abs(rhs[j].sum()) <= tol * abs(rhs[j]).sum() for j in free)
                status[i] = 'static_nonunique' if balanced else 'static_incompatible'
                continue
        if w != 0 and deficient:
            status[i] = 'singular'
            continue
        if smallest <= max(tol, 1e-12) * scale:
            status[i] = 'ill_conditioned'
            continue
        with np.errstate(over='ignore', invalid='ignore'):
            x = np.linalg.solve(d, rhs)
            channels = np.r_[x, weights @ x]
            error = np.max(np.abs(d @ x - rhs))
            if not np.isfinite(abs(channels)).all() or not np.isfinite(error):
                status[i] = 'unsafe'
                continue
        phasor[i], residual[i] = channels, error
        status[i] = 'static' if w == 0 else 'ok'

    amplitude = np.abs(phasor)
    defined = (omega[:, None] > 0) & (amplitude > tol * amplitude.max(axis=1, keepdims=True))
    phase = np.where(defined, np.angle(phasor), np.nan)
    return ResponseResult(omega, phasor, amplitude, phase, status, condition, residual)
