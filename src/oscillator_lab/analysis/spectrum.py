"""One-sided peak-amplitude spectra (not power spectral densities)."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Spectrum:
    frequency_hz: np.ndarray
    amplitude: np.ndarray
    resolution_hz: float
    nyquist_hz: float

    @property
    def omega_rad_s(self):
        return 2 * np.pi * self.frequency_hz


def amplitude_spectrum(t, samples, *, remove_mean=True, window='hann'):
    """Transform real samples shaped (time,) or (time, channel), in input units.

    Times are in seconds. Use a periodic Hann or None (rectangular). Mean
    removal precedes windowing; coherent-gain correction does not eliminate
    leakage or recover exact amplitudes of off-bin tones.
    """
    if np.iscomplexobj(t) or np.iscomplexobj(samples):
        raise ValueError('Expected real times and samples')
    t, samples = np.asarray(t, float), np.asarray(samples, float)
    if t.ndim != 1 or t.size < 2 or not np.isfinite(t).all():
        raise ValueError('Expected at least two finite sample times')
    if samples.ndim not in (1, 2) or len(samples) != t.size or not np.isfinite(samples).all():
        raise ValueError('Expected finite samples with time on axis zero')
    n = t.size
    dt = (t[-1] - t[0]) / (n - 1)
    if dt <= 0 or not np.allclose(np.diff(t), dt, atol=0, rtol=1e-8):
        raise ValueError('Sample times must be increasing and uniform')
    if window == 'hann':
        weights = np.hanning(n + 1)[:-1]
    elif window is None:
        weights = np.ones(n)
    else:
        raise ValueError('window must be hann or None')
    if remove_mean:
        samples = samples - samples.mean(axis=0)
    weighted = samples * (weights if samples.ndim == 1 else weights[:, None])
    amplitude = np.abs(np.fft.rfft(weighted, axis=0)) / weights.sum()
    amplitude[1:(n + 1) // 2] *= 2  # Only bins with a distinct negative partner.
    return Spectrum(np.fft.rfftfreq(n, dt), amplitude, 1 / (n * dt), 0.5 / dt)


def mass_com_spectrum(t, x, masses, **options):
    """Displacement amplitudes (m): one column per mass, then the COM."""
    x, masses = np.asarray(x), np.asarray(masses)
    if (x.ndim != 2 or masses.shape != (x.shape[1],) or not masses.size
            or np.iscomplexobj(masses) or not np.isfinite(masses).all() or np.any(masses <= 0)):
        raise ValueError('Provide one positive finite mass per displacement column')
    weights = masses / masses.max()
    com = x @ (weights / weights.sum())
    return amplitude_spectrum(t, np.column_stack((x, com)), **options)
