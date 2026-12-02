"""Assembly of dense chain matrices from ground and nearest-neighbor elements."""

import numpy as np


def _assemble(ground, link):
    diagonal = ground.copy()
    diagonal[:-1] += link
    diagonal[1:] += link
    return np.diag(diagonal) - np.diag(link, 1) - np.diag(link, -1)


def make_matrices(config):
    """Return (M, C, K), each shape (N,N), in kg, N s/m and N/m."""
    return (np.diag(config.masses), _assemble(config.b_ground, config.c_link),
            _assemble(config.k_ground, config.k_link))
