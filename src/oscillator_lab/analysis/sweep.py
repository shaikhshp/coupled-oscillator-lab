"""Independent, fixed-step time-domain frequency measurements."""

from dataclasses import dataclass, replace
from math import ceil, tau

import numpy as np

from ..physics.config import InitialConditions
from ..physics.matrices import make_matrices
from ..physics.simulator import Simulator
from .response import harmonic_response
from .steady_state import ATOL, RTOL, fit_steady_state


@dataclass
class SweepPoint:
    omega: float
    status: str
    phasor: np.ndarray
    rms: np.ndarray
    effective_h: float = np.nan
    end_time: float = 0.
    windows: int = 0
    condition: float = np.nan

    @property
    def amplitude(self):
        return np.abs(self.phasor)

    @property
    def phase(self):
        valid = (self.status == 'converged') & (self.amplitude > ATOL)
        return np.where(valid, np.angle(self.phasor), np.nan)


def _measure(config, p, h, budget, cancel, on_window):
    if cancel is not None and cancel():
        return 'cancelled'
    if not np.any(config.drive_amplitude):
        p.phasor.fill(0)
        return 'no_drive'
    if p.omega == 0:
        dc = harmonic_response(config, [0])
        p.phasor, p.condition = dc.phasor[0], dc.condition[0]
        return 'no_drive' if dc.status[0] == 'zero_drive' else str(dc.status[0])

    m = config.masses
    weights = m / m.max()
    weights /= weights.sum()
    _, C, K = make_matrices(config)
    L = np.block([[np.zeros_like(K), np.eye(config.n)], [-K/m[:, None], -C/m[:, None]]])
    eigen = np.linalg.eigvals(L)
    rate = np.max(np.abs(eigen))
    gamma = -np.max(eigen.real)
    if gamma <= 64*np.finfo(float).eps*rate:
        return 'nondecaying'
    period = tau / p.omega
    discard = max(5*period, 7/gamma)
    if discard + 10*period > budget:
        return 'unconverged'
    # Resolve the fastest homogeneous mode/decay as well as the drive.
    per_cycle = max(50, ceil(period / min(h, 0.12/rate)))
    dt = p.effective_h = period / per_cycle
    window = 5*per_cycle
    start = ceil(discard/dt)
    # Bound work and window storage even for finite but impractical requests.
    max_steps = 2_000_000
    if start + 2*window > max_steps or window*(config.n+1) > 2_000_000:
        return 'unsafe'
    zeros = np.zeros(config.n)
    sim = Simulator(replace(config, drive_omega=p.omega), InitialConditions(zeros, zeros), dt)
    previous = None
    step = 0
    while True:
        count = start if step == 0 else window
        if (step + count)*dt > budget or step + count > max_steps:
            return 'unconverged'
        sampling = step != 0
        if sampling:
            times = (step + np.arange(window))*dt
            samples = np.empty((window, config.n+1))
        for j in range(count):
            if j % 64 == 0 and cancel is not None and cancel():
                return 'cancelled'
            if sampling:
                samples[j, :-1] = sim.y[:config.n]
            sim.step()
            p.end_time = sim.t
        step += count
        if not sampling:
            continue
        samples[:, -1] = samples[:, :-1] @ weights
        fit = fit_steady_state(times, samples, p.omega)
        tol = ATOL + RTOL*fit.amplitude
        p.windows += 1
        p.rms, p.condition = fit.rms, fit.condition
        # An attracting solution to this purely harmonic drive has zero mean.
        if (previous is not None and previous.status == fit.status == 'ok'
                and np.all(abs(previous.offset) <= ATOL + RTOL*previous.amplitude)
                and np.all(abs(fit.offset) <= tol)
                and np.all(abs(previous.phasor - fit.phasor) <= tol)):
            if cancel is not None and cancel():
                return 'cancelled'
            p.phasor = fit.phasor
            if on_window is not None:
                on_window(p.omega, times, samples)
            return 'converged'
        previous = fit


def run_frequency_sweep(config, omega_grid, *, h=.005, max_duration=300., cancel=None, progress=None,
                        on_window=None):
    """Yield SweepPoint in grid order (rad/s); budget in simulated seconds per point.

    cancel() requests a final cancelled point and stops iteration. progress(point)
    runs once per yielded point. Mass channels precede fitted COM; phasors and
    residual RMS are in metres. Static phasors hold signed equilibrium positions.
    Unavailable measurements are NaN. Each harmonic run starts at rest at t=0.
    Optional on_window(omega, times, displacements) receives the final accepted samples.
    """
    for value in (h, max_duration):
        if np.ndim(value) or np.iscomplexobj(value) or not np.isfinite(value) or value <= 0:
            raise ValueError('h and max_duration must be finite positive scalars')
    for omega in omega_grid:
        if np.ndim(omega) or np.iscomplexobj(omega) or not np.isfinite(omega) or omega < 0:
            raise ValueError('frequencies must be finite nonnegative scalars')
        missing = np.full(config.n+1, np.nan)
        point = SweepPoint(float(omega), 'unsafe', missing.astype(complex), missing)
        try:
            with np.errstate(over='raise', divide='raise', invalid='raise'):
                point.status = _measure(config, point, h, max_duration, cancel, on_window)
        except (FloatingPointError, OverflowError, np.linalg.LinAlgError):
            point.status = 'unsafe'
        if progress is not None:
            progress(point)
        yield point
        if point.status == 'cancelled':
            break
