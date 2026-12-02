"""Mechanical observables in SI units for a chain snapshot."""

from dataclasses import dataclass

import numpy as np

from ..physics.forces import dissipation, drive_force


@dataclass(frozen=True)
class Observables:
    T: float
    V: float
    E: float
    W: float
    Q: float
    balance: float
    x_cm: float
    v_cm: float
    T_cm: float
    T_internal: float
    P_drive: float
    P_loss: float
    kinetic: np.ndarray
    local: np.ndarray
    link: np.ndarray


def observables(t, y, config, cached_matrices, E0):
    """Local energies exclude shared link springs; Q is positive loss in J."""
    m = np.asarray(config.masses)
    n = len(m)
    x, v = y[:n], y[n:2*n]
    W, Q = y[-2:]
    kinetic = 0.5*m*v*v
    ground = 0.5*np.asarray(config.k_ground)*x*x
    dx = np.diff(x)
    link = 0.5*np.asarray(config.k_link)*dx*dx
    T, V = kinetic.sum(), ground.sum() + link.sum()
    E = T + V
    total_mass = m.sum()
    weights = m / total_mass
    x_cm, v_cm = weights @ x, weights @ v
    dv = v - v_cm
    return Observables(T=T, V=V, E=E, W=W, Q=Q, balance=E-E0-W+Q,
                       x_cm=x_cm, v_cm=v_cm, T_cm=0.5*total_mass*v_cm*v_cm,
                       T_internal=(0.5*m*dv*dv).sum(), kinetic=kinetic,
                       P_drive=v @ drive_force(t, config), P_loss=dissipation(v, config),
                       local=kinetic + ground, link=link)
