"""Named simulation setups in SI units, independent of the widget layer."""

from math import sqrt

from ..physics.config import InitialConditions, SystemConfig


def _chain(*, ground=(9, 9), link=(4,), damping=0, force=0, omega=0,
           x=(0.1, 0), v=None):
    n = len(ground)
    zeros = (0,) * n
    config = SystemConfig(masses=(1,) * n, k_ground=ground, k_link=link,
                          b_ground=(damping,) * n, c_link=(0,) * (n - 1),
                          drive_amplitude=(force,) + zeros[1:],
                          drive_phase=zeros, drive_omega=omega)
    return config, InitialConditions(x, zeros if v is None else v), 0.005, 'rk4'


_SETUPS = {
    'Baseline': _chain(damping=0.2, force=1, omega=3),
    'Weak beating': _chain(link=(0.5,)),
    'Pure in-phase mode': _chain(x=(0.1, 0.1)),
    'Pure anti-phase mode': _chain(x=(0.1, -0.1)),
    'Free-free drift': _chain(ground=(0, 0), x=(0, 0), v=(0.1, 0.1)),
    'Resonance (upper mode)': _chain(damping=0.2, force=1, omega=sqrt(17), x=(0, 0)),
    'Strong damping': _chain(damping=10),
    # x2 = -(F0/k_link) cos(Omega*t) cancels the drive on mass 1.
    # Without damping, perturbations add natural oscillations that never decay.
    'Antiresonance: particular motion (nonattracting)': _chain(
        force=1, omega=sqrt(13), x=(0, -0.25)),
    'At rest': _chain(x=(0, 0)),
    'N=4 fixed-free chain': _chain(ground=(4, 0, 0, 0), link=(4, 4, 4), x=(0, 0, 0, 0.1)),
}

PRESETS = tuple(_SETUPS)


def preset(name: str) -> tuple[SystemConfig, InitialConditions, float, str]:
    """Return (system, initial state, step in seconds, method) by display name."""
    return _SETUPS[name]
