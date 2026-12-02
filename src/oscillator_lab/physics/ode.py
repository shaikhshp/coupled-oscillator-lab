"""First-order equations for displacements, velocities, work and heat."""

import numpy as np

from .forces import _restoring, dissipation, drive_force


def rhs(t, y, config, cached_matrices=None):
    """Derivative of the length 2N+2 state in m/s, m/s^2 and watts."""
    n = len(config.masses)
    if np.shape(y) != (2*n + 2,):
        raise ValueError("Expected augmented state [x, v, W, Q]")
    x, v = y[:n], y[n:2*n]
    drive = drive_force(t, config)
    spring = _restoring(x, config.k_ground, config.k_link)
    damping = _restoring(v, config.b_ground, config.c_link)
    acceleration = (spring + damping + drive) / config.masses
    return np.concatenate((v, acceleration, [v @ drive, dissipation(v, config)]))
