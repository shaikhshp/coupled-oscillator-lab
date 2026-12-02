"""Instantaneous forces, positive along the displacement axis."""

from dataclasses import dataclass

import numpy as np

from .config import _scalar, _vector


@dataclass(frozen=True)
class ForceDiagnostics:
    spring: np.ndarray
    damping: np.ndarray
    drive: np.ndarray
    total: np.ndarray
    acceleration: np.ndarray


def drive_force(t, config):
    """Applied forces (N) at scalar time t (s), one per mass."""
    return config.drive_amplitude * np.cos(config.drive_omega * _scalar(t, 't') + config.drive_phase)


def _restoring(state, ground, link):
    force = -ground * state
    tension = link * np.diff(state)
    force[:-1] += tension
    force[1:] -= tension
    return force


def dissipation(v, config):
    """Positive heat rate (W), evaluated before opposing link forces cancel."""
    dv = np.diff(v)
    return (config.b_ground * v) @ v + (config.c_link * dv) @ dv


def force_breakdown(t, x, v, config):
    """Resolve forces (N) and acceleration (m/s^2) for a single (N,) state pair."""
    spring = _restoring(_vector(x, 'x', config.n), config.k_ground, config.k_link)
    damping = _restoring(_vector(v, 'v', config.n), config.b_ground, config.c_link)
    drive = drive_force(t, config)
    total = spring + damping + drive
    return ForceDiagnostics(spring, damping, drive, total, total / config.masses)
