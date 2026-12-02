"""Fixed-step playback and sample storage for the GUI thread."""

import csv
import math
from time import monotonic

import numpy as np
from PySide6.QtCore import QObject, QTimer, Signal


_SCALARS = ('W', 'Q', 'E', 'balance', 'T', 'V', 'P_drive', 'P_loss',
            'T_cm', 'T_internal', 'x_cm', 'v_cm')
_UNITS = {'t': 's', 'x': 'm', 'x_cm': 'm', 'v': 'm/s', 'v_cm': 'm/s',
          'P_drive': 'W', 'P_loss': 'W'}  # remaining fields are energies in J


class Playback(QObject):
    changed = Signal()
    failed = Signal(str)
    capacity = 6000
    _max_steps = 64
    _budget_s = .008

    def __init__(self, sim=None, parent=None):
        super().__init__(parent)
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
        self.sim = None
        self.state = 'stopped'
        self._speed = 1.
        self.behind = False
        self.substeps = 0
        self._file = self._writer = None
        if sim is not None:
            self.set_sim(sim)

    def set_sim(self, sim):
        self._halt('stopped')
        self.stop_recording()
        self.sim = sim
        sim.reset()
        n = len(sim.config.masses)
        self._columns = {}
        self._header = []
        widths = {'x': n, 'v': n, 'local': n, 'link': n-1}
        for key in ('t', 'x', 'v', *_SCALARS, 'local', 'link'):
            start = len(self._header)
            unit = _UNITS.get(key, 'J')
            if key in widths:
                self._columns[key] = slice(start, start + widths[key])
                self._header.extend(f'{key}{i+1} [{unit}]' for i in range(widths[key]))
            else:
                self._columns[key] = start
                self._header.append(f'{key} [{unit}]')
        self._rows = np.empty((self.capacity, len(self._header)))
        self._next = self._size = 0
        self._sample()
        self.changed.emit()

    def restart(self):
        if self.sim is not None:
            self.set_sim(self.sim)

    def _halt(self, state):
        self.timer.stop()
        self.state = state
        self._debt = 0.
        self.behind = False
        self.substeps = 0

    def toggle(self):
        if self.sim is None:
            return
        if self.state == 'running':
            self._halt('paused')
        else:
            self._last = monotonic()
            self.state = 'running'
            self.timer.start()
        self.changed.emit()

    @property
    def speed(self):
        return self._speed

    @speed.setter
    def speed(self, value):
        value = float(value)
        if not math.isfinite(value) or value <= 0:
            raise ValueError('Playback speed must be finite and positive')
        if self.state == 'running':
            self._accrue()
        self._speed = value

    def _accrue(self):
        now = monotonic()
        self._debt += (now - self._last) * self.speed
        self._last = now
        return now

    def _sample(self):
        obs = self.sim.observables()
        n = len(self.sim.config.masses)
        y = self.sim.y
        row = self._rows[self._next]
        row[:] = (self.sim.t, *y[:2*n], *(getattr(obs, k) for k in _SCALARS),
                  *obs.local, *obs.link)
        self._next = (self._next + 1) % self.capacity
        self._size = min(self._size + 1, self.capacity)
        if self.recording:
            self._writer.writerow(row)

    def _advance(self):
        try:
            self.sim.step()
            self.substeps += 1
            self._sample()
        except (ArithmeticError, ValueError, RuntimeError, OSError) as exc:
            count = self.substeps
            self._halt('stopped')
            self.substeps = count
            try:
                self.stop_recording()
            finally:
                self.failed.emit(str(exc))
            return False
        return True

    def step(self):
        if self.state == 'paused':
            self.substeps = 0
            self._advance()
            self.changed.emit()

    def _tick(self):
        if self.state != 'running':
            return
        deadline = self._accrue() + self._budget_s
        self.substeps = 0
        h = self.sim.h
        while self._debt >= h and self.substeps < self._max_steps:
            if not self._advance():
                break
            self._debt -= h
            if monotonic() >= deadline:
                break
        self.behind = self._debt >= h
        self.changed.emit()

    def _ordered(self):
        if self._size < self.capacity:
            return self._rows[:self._size].copy()
        return np.concatenate((self._rows[self._next:], self._rows[:self._next]))

    def history(self):
        """Chronological snapshot; vector fields have shape (samples, components)."""
        if self.sim is None:
            return {}
        rows = self._ordered()
        return {key: rows[:, col] for key, col in self._columns.items()}

    def export_csv(self, path):
        with open(path, 'w', newline='', encoding='utf-8') as out:
            writer = csv.writer(out)
            writer.writerow(self._header)
            writer.writerows(self._ordered())

    @property
    def recording(self):
        return self._file is not None

    def record(self, path):
        """Start a new recording with the current sample (not the backlog)."""
        if self.sim is None:
            raise ValueError('No simulation to record')
        self.stop_recording()
        self._file = open(path, 'w', newline='', encoding='utf-8', buffering=1)
        try:
            self._writer = csv.writer(self._file)
            self._writer.writerow(self._header)
            self._writer.writerow(self._rows[self._next - 1])
        except OSError:
            self.stop_recording()
            raise

    def stop_recording(self):
        out = self._file
        self._file = self._writer = None
        if out is not None:
            try:
                out.close()
            except OSError as exc:
                self.failed.emit(f'Recording may be incomplete: {exc}')
