"""First-order equations for displacements, velocities, work and heat."""

import numpy as np

from .forces import drive_force
from .matrices import make_matrices


def rhs(t, y, config, cached_matrices=None):
    """Derivative of the length 2N+2 state in m/s, m/s^2 and watts."""
    _, C, K = make_matrices(config) if cached_matrices is None else cached_matrices
    n = len(config.masses)
    if np.shape(y) != (2*n + 2,):
        raise ValueError("Expected augmented state [x, v, W, Q]")
    x, v = y[:n], y[n:2*n]
    drive = drive_force(t, config)
    damping = C @ v
    acceleration = (drive - damping - K @ x) / config.masses
    return np.concatenate((v, acceleration, [v @ drive, v @ damping]))
