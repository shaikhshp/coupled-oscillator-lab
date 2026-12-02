"""Validated SI parameters for a nearest-neighbor oscillator chain."""

from dataclasses import dataclass

import numpy as np


def _finite(value, name):
    if np.iscomplexobj(value):
        raise ValueError(f"{name} must be real")
    a = np.asarray(value, dtype=float)
    if not np.isfinite(a).all():
        raise ValueError(f"{name} must be finite")
    return a


def _vector(value, name, size=None):
    a = _finite(value, name)
    if a.ndim != 1 or (a.size == 0 if size is None else a.size != size):
        raise ValueError(f"{name} must be a vector of length {size if size is not None else 'at least one'}")
    return a


def _scalar(value, name):
    a = _finite(value, name)
    if a.ndim != 0:
        raise ValueError(f"{name} must be a scalar")
    return float(a)


def _frozen_vector(value, name, size=None):
    a = _vector(value, name, size)
    # Immutable backing storage, independent of the caller's array.
    return np.frombuffer(a.tobytes(), dtype=a.dtype)


@dataclass(frozen=True, eq=False)
class SystemConfig:
    masses: np.ndarray
    k_ground: np.ndarray
    k_link: np.ndarray
    b_ground: np.ndarray
    c_link: np.ndarray
    drive_amplitude: np.ndarray
    drive_phase: np.ndarray
    drive_omega: float

    @property
    def n(self):
        return self.masses.size

    def __post_init__(self):
        masses = _frozen_vector(self.masses, 'masses')
        if np.any(masses <= 0):
            raise ValueError('masses must be positive')
        object.__setattr__(self, 'masses', masses)
        for name in ('k_ground', 'k_link', 'b_ground', 'c_link', 'drive_amplitude', 'drive_phase'):
            size = self.n - 1 if name.endswith('_link') else self.n
            a = _frozen_vector(getattr(self, name), name, size)
            if not name.startswith('drive_') and np.any(a < 0):
                raise ValueError(f'{name} must be nonnegative')
            object.__setattr__(self, name, a)
        omega = _scalar(self.drive_omega, 'drive_omega')
        if omega < 0:
            raise ValueError('drive_omega must be nonnegative')
        object.__setattr__(self, 'drive_omega', omega)


@dataclass(frozen=True, eq=False)
class InitialConditions:
    """Initial displacement (m) and velocity (m/s), both shape (N,)."""

    x0: np.ndarray
    v0: np.ndarray

    def __post_init__(self):
        x = _frozen_vector(self.x0, 'x0')
        object.__setattr__(self, 'x0', x)
        object.__setattr__(self, 'v0', _frozen_vector(self.v0, 'v0', x.size))
