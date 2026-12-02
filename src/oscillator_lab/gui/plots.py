"""Live plot pages. The controller owns the simulation and its sampled history."""

from time import monotonic

import numpy as np
from PySide6 import QtCore, QtWidgets as W
import pyqtgraph as pg

from ..analysis.convergence import compare_convergence
from ..analysis.modes import normal_modes
from ..analysis.spectrum import amplitude_spectrum
from ..physics.config import InitialConditions, SystemConfig


COLORS = ('#007b83', '#c66222', '#6257aa', '#298452', '#b24774', '#3570b0', '#84721f', '#a54541')


class _Page(W.QWidget):
    def __init__(self, title, views, redraw):
        super().__init__()
        self.title = title
        self.layout_box = W.QVBoxLayout(self)
        self.tools = W.QHBoxLayout()
        self.layout_box.addLayout(self.tools)
        self.view = W.QComboBox()
        self.view.addItems(views)
        if views:
            self.tools.addWidget(self.view)
        self.interval = W.QComboBox()
        for text, seconds in [('Last 15 s', 15), ('Last 30 s', 30), ('Full history', 0)]:
            self.interval.addItem(text, seconds)
        self.tools.addWidget(self.interval)
        self.interval.setToolTip('Windows use only the retained samples, not the recording file.')
        self.channels = W.QHBoxLayout()
        self.layout_box.addLayout(self.channels)
        self.plot = pg.PlotWidget(background='w')
        self.layout_box.addWidget(self.plot, 1)
        self.plot.addLegend(labelTextColor='#26364a')
        for axis in ('bottom', 'left'):
            item = self.plot.getAxis(axis)
            item.setPen('#455562')
            item.setTextPen('#374655')
            item.enableAutoSIPrefix(False)
        self.plot.showGrid(x=True, y=True, alpha=.15)
        self.status = W.QLabel()
        self.status.setWordWrap(True)
        self.layout_box.addWidget(self.status)
        self.checks = []
        self.lines = {}
        self.shape = None
        self.redraw = redraw
        self.axes = None
        self.view.currentIndexChanged.connect(redraw)
        self.interval.currentIndexChanged.connect(redraw)
        self.plot.scene().sigMouseMoved.connect(self.hover)

    def hover(self, point):
        vb = self.plot.getViewBox()
        if self.axes and vb.sceneBoundingRect().contains(point):
            p = vb.mapSceneToView(point)
            x, xu, y, yu = self.axes
            self.plot.setToolTip(f'{x}: {p.x():.6g} {xu}\n{y}: {p.y():.6g} {yu}')

    def reset(self, n):
        for box in self.checks:
            self.channels.removeWidget(box)
            box.hide()
            box.deleteLater()
        self.checks.clear()
        if self.title in ('Time', 'Phase', 'FFT'):
            for i in range(n + 1):
                box = W.QCheckBox('COM' if i == n else f'm{i+1}')
                box.setChecked(i < 2 or i == n)
                self.channels.addWidget(box)
                self.checks.append(box)
                box.toggled.connect(self.redraw)
        self.plot.clear()
        self.shape = None
        self.lines.clear()
        self.axes = None
        self.status.clear()

    def draw(self, axes, series):
        """Reuse items by label, dropping obsolete items only on view changes."""
        if self.axes != axes:
            self.axes = axes
            x, xu, y, yu = axes
            self.plot.setLabel('bottom', x, units=xu, color='#26364a')
            self.plot.setLabel('left', y, units=yu, color='#26364a')
            self.plot.enableAutoRange()
        keep = {label for label, *_ in series}
        for label in self.lines.keys() - keep:
            self.plot.removeItem(self.lines.pop(label))
        for label, x, y, i in series:
            if label not in self.lines:
                pen = pg.mkPen(COLORS[i % len(COLORS)], width=2)
                if label == 'COM':
                    pen = pg.mkPen('#394758', width=2, style=QtCore.Qt.PenStyle.DashLine)
                self.lines[label] = self.plot.plot(name=label, pen=pen)
            self.lines[label].setData(x, y)


class LabPlots(W.QTabWidget):
    exciteRequested = QtCore.Signal(int, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.history = self.sim = self.modes = None
        self._fft_timer = QtCore.QTimer(self)
        self._fft_timer.setSingleShot(True)
        self._fft_timer.timeout.connect(self._redraw)
        self.pages = {}
        for name, choices in [('Time', ['Position', 'Velocity']),
                              ('Energy', ['Budget', 'Power', 'Balance', 'Kinetic split', 'Local and link']),
                              ('Phase', []), ('Modes', ['Shape', 'Coordinate', 'Modal energy']),
                              ('FFT', ['Hz', 'rad/s']), ('Diagnostics', [])]:
            page = _Page(name, choices, self._redraw)
            self.pages[name] = page
            self.addTab(page, name)
        modes = self.pages['Modes']
        self.table = W.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(['Undamped frequency (rad/s)', 'Frequency (Hz)'])
        self.table.horizontalHeader().setSectionResizeMode(W.QHeaderView.ResizeMode.Stretch)
        self.table.setMaximumHeight(100)
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.currentCellChanged.connect(self._redraw)
        modes.layout_box.insertWidget(2, self.table)
        self.amplitude = W.QDoubleSpinBox()
        self.amplitude.setRange(-1000, 1000)
        self.amplitude.setDecimals(4)
        self.amplitude.setValue(.1)
        self.amplitude.setSuffix(' m')
        self.excite = W.QPushButton('Excite selected mode')
        self.excite.setEnabled(False)
        self.excite.clicked.connect(lambda: self.exciteRequested.emit(self.table.currentRow(), self.amplitude.value()))
        modes.tools.addWidget(self.amplitude)
        modes.tools.addWidget(self.excite)
        fft = self.pages['FFT']
        self.hann = W.QCheckBox('Hann window')
        self.dc = W.QCheckBox('Remove mean')
        for box in (self.hann, self.dc):
            box.setChecked(True)
            fft.tools.addWidget(box)
            box.toggled.connect(self._redraw)
        diagnostics = self.pages['Diagnostics']
        self.benchmark = W.QPushButton('Run SHO convergence benchmark')
        self.benchmark.clicked.connect(self._benchmark)
        diagnostics.tools.addWidget(self.benchmark)
        self.result = W.QLabel()
        self.result.setWordWrap(True)
        diagnostics.layout_box.addWidget(self.result)
        self.currentChanged.connect(self._redraw)

    def configure(self, config, initial, h, method):
        self.history = self.sim = None
        self.config, self.h, self.method = config, h, method
        self.modes = normal_modes(config)
        for page in self.pages.values():
            page.reset(config.n)
        self.table.setRowCount(config.n)
        for j, omega in enumerate(self.modes.omega):
            for col, value in enumerate((omega, omega / (2*np.pi))):
                self.table.setItem(j, col, W.QTableWidgetItem(f'{value:.7g}'))
        self.table.setCurrentCell(0, 0)
        self.excite.setEnabled(True)
        self._redraw()

    def _benchmark(self):
        # A fixed small reference, independent of the live run or its timestep.
        sho = SystemConfig([1], [9], [], [0], [], [0], [0], 0)

        def exact(t):
            angle = 3*t[:, None]
            return .1*np.cos(angle), -.3*np.sin(angle)

        rows = compare_convergence(sho, InitialConditions([.1], [0]), exact,
                                   sample_dt=.05, intervals=40)
        summary = ['SHO: x = 0.1 cos(3t) m, 0 to 2 s. Max position errors at h = 0.05, 0.025, 0.0125 s:']
        for method in ('euler', 'euler_cromer', 'rk4'):
            levels = [r for r in rows if r.method == method]
            errors = ', '.join(f'{r.x_error_m:.3g}' for r in levels)
            summary.append(f'{method}: {errors} m; final observed order {levels[-1].x_order:.2f}')
        self.result.setText('\n'.join(summary))

    def _redraw(self, *_):
        self._fft_timer.stop()
        self._next_fft = 0
        self.refresh(self.history, self.sim)

    def refresh(self, history, sim):
        self.history, self.sim = history, sim
        p = self.currentWidget()
        if self.modes is None or not isinstance(p, _Page):
            return
        view = p.view.currentText()
        if p.title == 'Modes':
            p.interval.setEnabled(view != 'Shape')
        j = self.table.currentRow()
        if p.title == 'Modes' and view == 'Shape' and j >= 0:
            if p.shape is None or p.shape[0] != j:
                if p.shape is not None:
                    p.plot.removeItem(p.shape[1])
                p.draw(('Mass index', '', f'Mode {j+1} shape', '1/sqrt(kg)'), [])
                bars = pg.BarGraphItem(x=np.arange(1, self.config.n+1), width=.65,
                                       height=self.modes.phi[:, j], brush=COLORS[j % len(COLORS)])
                p.plot.addItem(bars)
                p.shape = (j, bars)
                p.status.setText('Undamped basis; damping can couple modal coordinates.')
            return
        if p.shape is not None:
            p.plot.removeItem(p.shape[1])
            p.shape = None
        if history is None or not len(history['t']):
            for line in p.lines.values():
                line.clear()
            p.status.setText('Waiting for samples.')
            return
        t = history['t']
        seconds = p.interval.currentData()
        s = slice(t.searchsorted(t[-1]-seconds) if seconds else 0, None)
        t = t[s]
        axes = ('Time', 's')
        series = []
        status = f'{self.method} | h = {self.h:g} s | t = {t[-1]:.6g} s'
        if p.title in ('Time', 'Phase', 'FFT'):
            selected = [(i, b.text()) for i, b in enumerate(p.checks) if b.isChecked()]

            def channel(key, i):
                return history[key][s, i] if i < self.config.n else history[key+'_cm'][s]

            if p.title == 'FFT':
                remaining = self._next_fft - monotonic()
                if remaining > 0 and len(t) > 1:
                    # A pause or a single step may be the last refresh delivered.
                    if not self._fft_timer.isActive():
                        self._fft_timer.start(max(1, int(remaining * 1000)))
                    return
                self._next_fft = monotonic() + .25
                axes = ('Sampled frequency', view, 'Displacement amplitude', 'm')
                if selected:
                    try:
                        samples = np.column_stack([channel('x', i) for i, _ in selected])
                        fft = amplitude_spectrum(t, samples, remove_mean=self.dc.isChecked(),
                                                 window='hann' if self.hann.isChecked() else None)
                    except ValueError as exc:
                        status = str(exc)
                    else:
                        f = fft.frequency_hz if view == 'Hz' else fft.omega_rad_s
                        series = [(name, f, fft.amplitude[:, k], i) for k, (i, name) in enumerate(selected)]
                        status = (f'{len(t)} samples | dt = {0.5/fft.nyquist_hz:.6g} s | '
                                  f'resolution {fft.resolution_hz:.5g} Hz | Nyquist {fft.nyquist_hz:.5g} Hz. '
                                  'Sampled motion may include transients.')
            elif p.title == 'Phase':
                axes = ('Displacement', 'm', 'Velocity', 'm/s')
                series = [(name, channel('x', i), channel('v', i), i) for i, name in selected]
            else:
                velocity = view == 'Velocity'
                axes += (view, 'm/s' if velocity else 'm')
                series = [(name, t, channel('v' if velocity else 'x', i), i) for i, name in selected]
        elif p.title == 'Energy':
            axes += (view, 'W' if view == 'Power' else 'J')
            keys = {'Budget': ('T', 'V', 'E', 'W', 'Q'), 'Power': ('P_drive', 'P_loss'),
                    'Balance': ('balance',), 'Kinetic split': ('T', 'T_cm', 'T_internal')}
            if view == 'Local and link':
                for key in ('local', 'link'):
                    for i in range(history[key].shape[1]):
                        series.append((f'{key} {i+1}', t, history[key][s, i], len(series)))
                status += ' | Local energies exclude the shared springs.'
            else:
                series = [(key, t, history[key][s], i) for i, key in enumerate(keys[view])]
                if view == 'Budget':
                    expected = (sim.E0 + history['W'][s] - history['Q'][s] if sim is not None
                                else history['E'][s] - history['balance'][s])
                    series.append(('E0 + W - Q', t, expected, 5))
        elif p.title == 'Modes':
            if j < 0:
                return
            projection = self.modes.projection[j]
            q = history['x'][s] @ projection
            if view == 'Coordinate':
                axes += ('Modal coordinate', 'sqrt(kg) m')
                y = q
            else:
                axes += ('Modal energy', 'J')
                y = .5*((history['v'][s] @ projection)**2 + (self.modes.omega[j]*q)**2)
            series = [(f'Mode {j+1}', t, y, j)]
        else:
            axes += ('Energy balance residual', 'J')
            series = [('E - E0 - W + Q', t, history['balance'][s], 0)]
            status += (f' | {self.config.n} masses, total {self.config.masses.sum():g} kg'
                       f' | drive setting {self.config.drive_omega:g} rad/s'
                       f' | residual {history["balance"][-1]:.4g} J')
            if self.method == 'euler':
                status += ' | Forward Euler can introduce artificial energy growth.'
        p.draw(axes, series)
        p.status.setText(status)

    def export_png(self, path):
        """Save the current page including its axes, legend and settings."""
        if not self.currentWidget().grab().save(str(path), 'PNG'):
            raise OSError(f'Could not save plot to {path}')
