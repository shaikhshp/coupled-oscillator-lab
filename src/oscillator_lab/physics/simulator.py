"""Fixed-parameter, fixed-step simulation independent of rendering time."""

import warnings

import numpy as np

from ..analysis.energy import observables
from .integrators import euler_cromer_step, euler_step, rk4_step
from .matrices import make_matrices
from .ode import rhs


def _screen(config, matrices, h, method):
    M, C, K = matrices
    if method == 'euler_cromer':
        # Strict damped kick-drift stability boundary; at h*w=2 an
        # undamped oscillator has a defective amplification matrix.
        if np.linalg.eigvalsh(4*M - 2*h*C - h*(h*K))[0] <= 0:
            raise ValueError('Unstable Euler-Cromer timestep; reduce h')
        return

    # Use spring extensions and mass-weighted velocities for the spectrum.
    # This avoids splitting a defective free-translation zero eigenvalue.
    root_m = np.sqrt(config.masses)
    eye = np.eye(len(root_m))
    springs = np.vstack((np.sqrt(config.k_ground)[:, None]*eye,
                         np.sqrt(config.k_link)[:, None]*np.diff(eye, axis=0))) / root_m
    springs = springs[np.any(springs, axis=1)]
    s = len(springs)
    L = np.block([[np.zeros((s, s)), springs],
                  [-springs.T, -C/root_m[:, None]/root_m]])
    z = np.linalg.eigvals(h*L)
    if method == 'euler':
        unstable = np.any(np.abs(1 + z) > 1 + 1e-12)
        message = 'Forward Euler is educational; oscillatory energy can grow artificially.'
        if unstable:
            message += ' This timestep is unstable.'
        warnings.warn(message, RuntimeWarning, stacklevel=3)
    elif np.any(np.abs(1 + z*(1 + z*(1/2 + z*(1/6 + z/24)))) > 1 + 1e-12):
        raise ValueError('Unstable RK4 timestep; reduce h')


class Simulator:
    """A run with augmented float64 state [x (m), v (m/s), W (J), Q (J)]."""

    def __init__(self, config, initial, h=0.005, method='rk4'):
        methods = {'rk4': rk4_step, 'euler': euler_step, 'euler_cromer': euler_cromer_step}
        if method not in methods:
            raise ValueError(f'Unknown integration method: {method}')
        self._h = float(h)
        if not np.isfinite(self.h) or self.h <= 0:
            raise ValueError('h must be finite and positive')
        self._method = method
        self._advance = methods[method]
        self._config = config
        self._ic = initial
        shape = (len(config.masses),)
        if np.shape(initial.x0) != shape or np.shape(initial.v0) != shape:
            raise ValueError('Initial displacements and velocities must match the masses')
        self._initial = np.concatenate((initial.x0, initial.v0, [0., 0.])).astype(float)
        if not np.isfinite(self._initial).all():
            raise ValueError('Initial state must be finite')
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            self._matrices = make_matrices(config)
            _screen(config, self._matrices, self.h, method)
            _, C, K = self._matrices
            root = np.sqrt(config.masses)
            if self.h * np.sqrt(np.linalg.eigvalsh(K/root[:, None]/root)[-1]) > 2*np.pi/50:
                warnings.warn('Fastest natural mode has fewer than 50 steps per cycle; check convergence.',
                              RuntimeWarning, stacklevel=2)
            # Largest drag/mass rate bounds how quickly drag can relax velocity.
            if self.h * np.linalg.eigvalsh(C/root[:, None]/root)[-1] > 0.1:
                warnings.warn('Fastest damping timescale has fewer than 10 steps per decay time; check convergence.',
                              RuntimeWarning, stacklevel=2)
            if np.any(config.drive_amplitude) and self.h * config.drive_omega > 2*np.pi/50:
                warnings.warn('Drive has fewer than 50 solver steps per cycle; check convergence.',
                              RuntimeWarning, stacklevel=2)
            self._E0 = self._measure(0., self._initial, 0.).E
        self.reset()

    @property
    def config(self):
        return self._config

    @property
    def initial(self):
        return self._ic

    @property
    def method(self):
        return self._method

    @property
    def E0(self):
        return self._E0

    @property
    def h(self):
        return self._h

    @property
    def t(self):
        return self._steps * self.h

    @property
    def y(self):
        return self._y.copy()

    def reset(self):
        self._steps = 0
        self._y = self._initial.copy()

    def _measure(self, t, y, baseline):
        result = observables(t, y, self.config, self._matrices, baseline)
        if not all(np.all(np.isfinite(value)) for value in vars(result).values()):
            raise FloatingPointError('Nonfinite oscillator observable')
        return result

    def observables(self):
        return self._measure(self.t, self._y, self.E0)

    def step(self):
        """Commit one step only if both state and diagnostics are representable."""
        next_t = (self._steps + 1) * self.h
        if not np.isfinite(next_t) or next_t <= self.t:
            raise FloatingPointError('Simulation clock cannot advance')
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            candidate = self._advance(rhs, self.t, self._y, self.h, self.config, self._matrices)
            if not np.isfinite(candidate).all():
                raise FloatingPointError('Nonfinite oscillator state')
            self._measure(next_t, candidate, self.E0)
        self._y = candidate
        self._steps += 1
        return self.y
