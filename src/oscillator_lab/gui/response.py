"""Frequency response of a fixed system. All widget updates run on the GUI thread."""

import csv
import json
from pathlib import Path
from collections import Counter
from threading import Event

import numpy as np
from PySide6 import QtCore as QtC, QtWidgets as QtW
import pyqtgraph as pg

from ..analysis.modes import normal_modes
from ..analysis.response import harmonic_response
from ..analysis.sweep import run_frequency_sweep
from ..physics.config import SystemConfig


class FrequencySweepWorker(QtC.QObject):
    result = QtC.Signal(int, object)
    failed = QtC.Signal(int, str)
    finished = QtC.Signal()

    def __init__(self, generation, config, h, grid, cancel):
        super().__init__()
        self.generation, self.config, self.h = generation, config, h
        self.grid, self.cancel = tuple(grid), cancel

    @QtC.Slot()
    def run(self):
        try:
            for point in run_frequency_sweep(self.config, self.grid, h=self.h,
                                             cancel=self.cancel.is_set):
                self.result.emit(self.generation, point)
        except Exception as exc:
            self.failed.emit(self.generation, str(exc))
        finally:
            self.finished.emit()


def _counts(statuses):
    return ', '.join(f'{n} {status}' for status, n in Counter(statuses).items())


class ResponsePanel(QtW.QWidget):
    """Configure with an immutable SystemConfig. Owners should call shutdown on close."""

    point_received = QtC.Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._generation = 0
        self._closed = False
        self._thread = self._worker = self._cancel = None
        self.config = self.response = None
        self.points = []
        self.toggles, self.overlays = [], []

        layout = QtW.QVBoxLayout(self)
        controls = QtW.QHBoxLayout()
        layout.addLayout(controls)
        self.low, self.high = QtW.QDoubleSpinBox(), QtW.QDoubleSpinBox()
        self.samples = QtW.QSpinBox()
        self.samples.setRange(2, 64)
        self.samples.setValue(7)
        for box in (self.low, self.high):
            box.setDecimals(6)
            box.setRange(0, 1e9)
        self.high.setValue(6)
        for label, box in [('From (rad/s)', self.low), ('To (rad/s)', self.high),
                           ('Sweep points', self.samples)]:
            controls.addWidget(QtW.QLabel(label))
            controls.addWidget(box)
            box.setKeyboardTracking(False)
            box.valueChanged.connect(self._refresh)
        self.start = QtW.QPushButton('Run sweep')
        self.stop = QtW.QPushButton('Cancel')
        controls.addWidget(self.start)
        controls.addWidget(self.stop)
        self.start.clicked.connect(self.start_sweep)
        self.stop.clicked.connect(self.cancel_sweep)
        self.start.setEnabled(False)
        self.stop.setEnabled(False)

        self.channels = QtW.QHBoxLayout()
        layout.addLayout(self.channels)
        self.canvas = pg.GraphicsLayoutWidget()
        self.canvas.setBackground('w')
        layout.addWidget(self.canvas, 1)
        self.plots = [self.canvas.addPlot(row=i, col=0) for i in range(2)]
        for plot, label, unit in zip(self.plots, ['Displacement magnitude', 'Cosine phase'], ['m', 'rad']):
            plot.setLabel('left', label, units=unit, color='#273547')
            plot.setLabel('bottom', 'Drive angular frequency', units='rad/s', color='#273547')
            for side in ('left', 'bottom'):
                plot.getAxis(side).setTextPen('#273547')
                plot.getAxis(side).enableAutoSIPrefix(False)
            plot.showGrid(x=True, y=True, alpha=.2)
        self.plots[1].setXLink(self.plots[0])
        self.theory = QtW.QLabel('Configure a system to view its response.')
        self.status = QtW.QLabel()
        self.progress = QtW.QProgressBar()
        for widget in (self.theory, self.status, self.progress):
            layout.addWidget(widget)

    def configure(self, config: SystemConfig, h):
        if self._closed:
            raise RuntimeError('Response panel has shut down')
        if not isinstance(config, SystemConfig) or np.ndim(h) or not np.isrealobj(h) or not np.isfinite(h) or h <= 0:
            raise ValueError('Expected SystemConfig and a finite positive timestep')
        self.config, self.h = config, float(h)
        self._refresh()

    def _invalidate(self):
        self._generation += 1
        if self._cancel is not None:
            self._cancel.set()
        self.stop.setEnabled(False)

    @QtC.Slot()
    def _refresh(self):
        if self.config is None or self._closed:
            return
        self._invalidate()
        self.response = None
        self.sweep_state = 'not_started'
        self.points.clear()
        self.progress.setRange(0, self.samples.value())
        self.progress.setValue(0)
        self.status.clear()
        self.start.setEnabled(False)
        visibility = {box.text(): box.isChecked() for box in self.toggles}
        for box in self.toggles:
            self.channels.removeWidget(box)
            box.hide()
            box.deleteLater()
        self.toggles.clear()
        self.overlays.clear()
        for plot in self.plots:
            plot.clear()
        lo, hi = self.low.value(), self.high.value()
        if lo >= hi:
            self.theory.setText('Choose a maximum frequency greater than the minimum.')
            return
        try:
            modes = normal_modes(self.config).omega
            self.grid = np.linspace(lo, hi, self.samples.value())
            # Include exact modes (poles may otherwise fall between pixels) and fit locations.
            grid = np.unique(np.r_[np.linspace(lo, hi, 241), self.grid, modes[(lo <= modes) & (modes <= hi)]])
            self.response = r = harmonic_response(self.config, grid)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
            self.theory.setText(f'Cannot compute response: {exc}')
            return
        self.names = [f'Mass {i + 1}' for i in range(self.config.n)] + ['COM']
        for i, name in enumerate(self.names):
            from .scene import COLORS
            color = '#304665' if name == 'COM' else COLORS[i % len(COLORS)]
            box = QtW.QCheckBox(name)
            box.setStyleSheet(f'color: {pg.mkColor(color).name()}; background: white')
            self.channels.addWidget(box)
            self.toggles.append(box)
            fits = []
            for plot, values in zip(self.plots, (r.amplitude, r.phase)):
                data = values[:, i].copy()
                if values is r.phase:
                    data[1:][np.abs(np.diff(data)) > np.pi] = np.nan
                curve = plot.plot(grid, data, pen=pg.mkPen(color, width=2), connect='finite')
                fit = plot.plot(pen=None, symbol='o', symbolSize=7, symbolBrush=color, symbolPen='w')
                fits.append(fit)
                box.toggled.connect(curve.setVisible)
                box.toggled.connect(fit.setVisible)
                curve.setVisible(visibility.get(name, True))
                fit.setVisible(visibility.get(name, True))
            box.setChecked(visibility.get(name, True))
            self.overlays.append(fits)
        for plot in self.plots:
            for mode in modes:
                plot.addLine(x=mode, pen=pg.mkPen('#8795a2', style=QtC.Qt.PenStyle.DashLine))
            plot.addLine(x=self.config.drive_omega, pen='#bb5228')
        self.plots[0].setXRange(lo, hi, padding=0)
        self.theory.setText('Particular solution: ' + _counts(r.status) +
                           '. Dashed: undamped modes; orange: drive; dots: converged RK4 fits.')
        self.theory.setWordWrap(True)
        self.start.setEnabled(self._thread is None)

    @QtC.Slot()
    def start_sweep(self):
        if self._closed or self._thread is not None or self.response is None:
            return
        self._generation += 1
        self.sweep_state = 'running'
        self.points.clear()
        for fits in self.overlays:
            for fit in fits:
                fit.clear()
        self.progress.setValue(0)
        self.status.setText('Running RK4 sweep from rest...')
        self.start.setEnabled(False)
        self.stop.setEnabled(True)
        self._cancel = Event()
        self._thread = thread = QtC.QThread(self)
        self._worker = worker = FrequencySweepWorker(self._generation, self.config, self.h,
                                                     self.grid, self._cancel)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(self._receive)
        worker.failed.connect(self._failed)
        # quit must not depend on delivery of a GUI event while shutdown waits.
        worker.finished.connect(thread.quit, QtC.Qt.ConnectionType.DirectConnection)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._finished)
        thread.start()

    @QtC.Slot(int, object)
    def _receive(self, generation, point):
        if generation != self._generation:
            return
        self.points.append(point)
        fitted = [p for p in self.points if p.status == 'converged']
        for i, (amp, phase) in enumerate(self.overlays):
            x = [p.omega for p in fitted]
            amp.setData(x, [p.amplitude[i] for p in fitted])
            phase.setData(x, [p.phase[i] for p in fitted])
        summary = _counts(p.status for p in self.points)
        if fitted:
            errors = [np.abs(p.phasor - self.response.phasor[self.response.omega.searchsorted(p.omega)])
                      for p in fitted]
            valid = np.asarray(errors)[np.isfinite(errors)]
            if valid.size:
                summary += f'; max complex displacement error: {valid.max():.3g} m'
        self.progress.setValue(len(self.points))
        if len(self.points) == len(self.grid):
            self.sweep_state = 'finished'
        self.status.setText(summary)
        self.point_received.emit(point)

    @QtC.Slot(int, str)
    def _failed(self, generation, message):
        if generation == self._generation:
            self.sweep_state = 'failed'
            self.status.setText(f'Sweep failed: {message}')

    @QtC.Slot()
    def _finished(self):
        if not self._closed:
            self._retire()

    def _retire(self):
        if self._thread is not None:
            self._thread.wait()
            self._thread.deleteLater()
            self._thread = self._worker = self._cancel = None
            self.stop.setEnabled(False)
            self.start.setEnabled(not self._closed and self.response is not None)

    @QtC.Slot()
    def cancel_sweep(self):
        if self._thread is not None:
            self._invalidate()
            self.sweep_state = 'cancelled'
            self.status.setText(f'Cancelled after {len(self.points)} accepted grid points.')

    def shutdown(self):
        if self._closed:
            return
        self._closed = True
        self._invalidate()
        self.start.setEnabled(False)
        thread = self._thread
        if thread is not None:
            # Keep painting and dispatching timers during cooperative unwind, but
            # do not admit new user actions while the owner is closing.
            loop = QtC.QEventLoop()
            thread.finished.connect(loop.quit, QtC.Qt.ConnectionType.QueuedConnection)
            if not thread.isFinished():
                loop.exec(QtC.QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        self._retire()

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)

    def export_csv(self, path):
        """Export all channels, including masked values and non-fit status rows."""
        if self.response is None:
            raise ValueError('No response to export')
        r = self.response
        with open(path, 'w', newline='', encoding='utf-8') as stream:
            writer = csv.writer(stream)
            writer.writerow(('source', 'omega_rad_s', 'channel', 'status', 'amplitude_m', 'phase_rad',
                             'real_m', 'imag_m', 'fit_rms_m', 'complex_error_m', 'effective_h_s'))
            for j, omega in enumerate(r.omega):
                for i, name in enumerate(self.names):
                    z = r.phasor[j, i]
                    writer.writerow(('analytic', omega, name, r.status[j], r.amplitude[j, i],
                                     r.phase[j, i], z.real, z.imag, '', '', ''))
            for p in self.points:
                ref = r.phasor[r.omega.searchsorted(p.omega)]
                for i, name in enumerate(self.names):
                    z = p.phasor[i]
                    writer.writerow(('sweep', p.omega, name, p.status, p.amplitude[i], p.phase[i],
                                     z.real, z.imag, p.rms[i], abs(z-ref[i]), p.effective_h))
        metadata = dict(schema_version=1, units='SI',
                        system={k: np.asarray(v).tolist() for k, v in vars(self.config).items()},
                        initial=dict(x0=[0.]*self.config.n, v0=[0.]*self.config.n),
                        numerics=dict(method='rk4', h=self.h), omega_grid_rad_s=self.grid.tolist(),
                        sweep_state=self.sweep_state, processed_points=len(self.points),
                        max_duration_s=300., fit_window_cycles=5,
                        note='Each grid value replaces drive_omega; CSV reports actual step per point.')
        Path(str(path)+'.sweep.json').write_text(json.dumps(metadata, indent=2)+'\n', encoding='utf-8')

    def export_png(self, path):
        if self.response is None:
            raise ValueError('No response to export')
        if not self.grab().save(str(path), 'PNG'):
            raise OSError(f'Cannot write PNG: {path}')
