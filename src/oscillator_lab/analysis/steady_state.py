"""Cosine-referenced displacement fits, independent of the oscillator model."""

from dataclasses import dataclass

import numpy as np


ATOL = 1e-6  # metres
RTOL = 1e-3


@dataclass(frozen=True)
class FitResult:
    phasor: np.ndarray
    offset: np.ndarray
    rms: np.ndarray
    condition: float

    @property
    def amplitude(self):
        return np.abs(self.phasor)

    @property
    def status(self):
        """Window quality only; even a clean harmonic window does not prove settling."""
        if self.condition > 1e10:
            return 'ill_conditioned'
        if not np.all(self.rms <= ATOL + RTOL*self.amplitude):
            return 'poor_fit'
        return 'ok'

    @property
    def phase(self):
        return np.where((self.status == 'ok') & (self.amplitude > ATOL), np.angle(self.phasor), np.nan)


def fit_steady_state(t_samples, x_samples, omega):
    """Fit real displacement (samples, channels) in metres at omega rad/s.

    A 1-D displacement is one channel. Times in seconds are absolute (the
    returned phase is relative to t=0). rms is per-channel residual RMS in m.
    """
    if any(np.iscomplexobj(v) for v in (t_samples, x_samples, omega)):
        raise ValueError('fit inputs must be real')
    t = np.asarray(t_samples, dtype=float)
    x = np.asarray(x_samples, dtype=float)
    if x.ndim == 1:
        x = x[:, None]
    if (t.ndim != 1 or len(t) < 3 or x.ndim != 2 or x.shape[0] != t.size
            or not x.shape[1] or not np.isfinite(x).all() or not np.isfinite(t).all()
            or np.ndim(omega) or not np.isfinite(omega) or omega <= 0):
        raise ValueError('expected finite matching samples and positive frequency')
    dt = np.diff(t)
    if dt[0] <= 0 or not np.allclose(dt, np.mean(dt), rtol=1e-8, atol=0):
        raise ValueError('times must increase uniformly')
    if omega * np.mean(dt) >= np.pi * (1 - 8*np.finfo(float).eps):
        raise ValueError('fit frequency must be below the Nyquist frequency')
    angle = omega * t
    design = np.column_stack((np.cos(angle), np.sin(angle), np.ones(t.size)))
    coeff, _, rank, s = np.linalg.lstsq(design, x, rcond=None)
    if rank != 3:
        raise ValueError('degenerate sinusoidal fit')
    rms = np.sqrt(np.mean((x - design @ coeff)**2, axis=0))
    return FitResult(coeff[0] - 1j*coeff[1], coeff[2], rms, s[0]/s[-1])
