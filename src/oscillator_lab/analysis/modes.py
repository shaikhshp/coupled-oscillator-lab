"""Undamped normal modes of a linear oscillator chain."""

from dataclasses import dataclass

import numpy as np
from scipy.linalg import eigh, svd

from ..physics.config import _vector
from ..physics.matrices import make_matrices


@dataclass(frozen=True)
class ModeResult:
    omega: np.ndarray
    phi: np.ndarray
    modal_damping: np.ndarray
    projection: np.ndarray

    def project(self, x, v=None):
        """Return modal coordinates q, or (q, qdot) if velocity is supplied."""
        n = self.omega.size
        q = self.projection @ _vector(x, 'x', n)
        if v is None:
            return q
        return q, self.projection @ _vector(v, 'v', n)

    def energies(self, x, v):
        """Mechanical energy per mass-normalized mode (J), also for zero modes."""
        q, qdot = self.project(x, v)
        return 0.5 * (qdot**2 + (self.omega*q)**2)


def _soft_modes(mass, ground, links):
    # Factor K = R.T R without subtracting nearly equal stiffnesses. After
    # eliminating one mass its anchor and outgoing spring act in series.
    r = np.zeros((mass.size, mass.size))
    anchor = ground[0]
    for i, link in enumerate(links):
        pivot = np.sqrt(anchor + link)
        r[i, i] = pivot
        r[i, i+1] = -link / pivot
        lo, hi = sorted((anchor, link))
        anchor = ground[i+1] + lo / (1 + lo / hi)
    r[-1, -1] = np.sqrt(anchor)
    scale = np.sqrt(mass)
    _, freq, vt = svd(r / scale, lapack_driver='gesvd')
    return freq[::-1], vt[::-1].T / scale[:, None]


def normal_modes(config):
    """Return sorted frequencies (rad/s), mass-normalized columns and Phi.T C Phi."""
    m, _, k = make_matrices(config)
    n = config.n
    phi = np.zeros((n, n))
    omega = np.empty(n)
    start = 0
    for stop in [*(np.flatnonzero(config.k_link == 0) + 1), n]:
        s = slice(start, stop)
        lam, shapes = eigh(k[s, s], m[s, s])
        free = not config.k_ground[s].any()
        if free or lam[0] <= np.sqrt(np.finfo(float).eps) * lam[-1]:
            # The assembled diagonal can round away a weak anchor or link.
            freq, shapes = _soft_modes(config.masses[s], config.k_ground[s],
                                       config.k_link[start:stop-1])
        else:
            freq = np.sqrt(lam)
        if free:
            freq[0] = 0
            shapes[:, 0] = 1 / np.sqrt(config.masses[s].sum())
        omega[s], phi[s, s] = freq, shapes
        start = stop
    order = np.argsort(omega, kind='stable')
    phi = phi[:, order]
    phi *= np.sign(phi[np.argmax(abs(phi), axis=0), np.arange(n)])
    gradients = np.diff(phi, axis=0)
    damping = (phi.T @ (config.b_ground[:, None]*phi)
               + gradients.T @ (config.c_link[:, None]*gradients))
    return ModeResult(omega[order], phi, damping, phi.T * config.masses)
