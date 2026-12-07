"""The applied experiment, draft editor, playback and analysis share one controller."""
import json
import warnings
from pathlib import Path

import numpy as np
from PySide6 import QtCore as C, QtWidgets as W

from ..headless import load_run, save_preset
from ..physics.simulator import Simulator
from .editor import ParameterPanel
from .playback import Playback
from .plots import LabPlots
from .presets import PRESETS, preset
from .response import ResponsePanel
from .scene import ScenePanel


class MainWindow(W.QMainWindow):
    def __init__(self):
        super().__init__()
        title = 'Coupled Oscillator Lab: Normal Modes, Beating and Driven Response'
        self.setWindowTitle(title)
        available = self.screen().availableGeometry()
        self.resize(min(1280, available.width() - 16), min(760, available.height() - 48))
        self.playback = Playback(parent=self)
        self.notice = ''
        self.scene = ScenePanel()
        self.editor = ParameterPanel()
        self.plots = LabPlots()
        self.response = ResponsePanel()
        self.plots.insertTab(5, self.response, 'Response')
        self.editor.applyRequested.connect(self.apply)
        self.plots.exciteRequested.connect(self.excite)
        self.playback.changed.connect(self.render)
        self.playback.failed.connect(self.error)

        self.toolbar = bar = self.addToolBar('Experiment and playback')
        bar.setMovable(False)
        brand = W.QLabel(' OSCILLATOR LAB ')
        brand.setStyleSheet('color:#007b83;font-size:17px;font-weight:bold')
        bar.addWidget(brand)
        self.selector = W.QComboBox()
        self.selector.setAccessibleName('Experiment preset')
        self.selector.addItems(PRESETS)
        self.selector.setMaximumWidth(230)
        self.selector.setToolTip('Load an experiment and restart at t = 0')
        self.selector.textActivated.connect(self.choose_preset)
        bar.addWidget(self.selector)
        bar.addSeparator()
        self.run_action = bar.addAction('Run', self.playback.toggle)
        self.step_action = bar.addAction('Step', self.playback.step)
        self.run_action.setShortcut('F5')
        self.step_action.setShortcut('F6')
        bar.addAction('Restart', self.restart).setShortcut('Ctrl+R')
        self.speed = W.QComboBox()
        self.speed.setAccessibleName('Playback speed')
        for s in (.25, .5, 1., 2., 4.):
            self.speed.addItem(f'{s:g}x', s)
        self.speed.setCurrentIndex(2)
        self.speed.setToolTip('Playback speed; does not change solver timestep')
        self.speed.currentIndexChanged.connect(lambda: setattr(self.playback, 'speed', self.speed.currentData()))
        bar.addWidget(self.speed)
        bar.addSeparator()
        for label, kind, key in [('Save setup', 'save', 'Ctrl+S'), ('Load setup', 'load', 'Ctrl+O')]:
            bar.addAction(label, lambda checked=False, k=kind: self.file_action(k)).setShortcut(key)
        export = W.QToolButton()
        export.setText('Export')
        export.setAccessibleName('Export results')
        export.setFocusPolicy(C.Qt.FocusPolicy.StrongFocus)
        export.setPopupMode(W.QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = W.QMenu(export)
        for label, kind in [('Retained trajectory (CSV)', 'history'), ('Response table (CSV)', 'response'),
                            ('Current analysis view (PNG)', 'plot'), ('Application screenshot (PNG)', 'screen')]:
            menu.addAction(label, lambda checked=False, k=kind: self.file_action(k))
        export.setMenu(menu)
        bar.addWidget(export)
        self.record_action = bar.addAction('Record...', lambda: self.file_action('record'))
        bar.addAction('Help', self.help).setShortcut('F1')
        for action in bar.actions():
            button = bar.widgetForAction(action)
            if isinstance(button, W.QToolButton):
                button.setFocusPolicy(C.Qt.FocusPolicy.StrongFocus)

        main = W.QSplitter(C.Qt.Orientation.Horizontal)
        workspace = W.QSplitter(C.Qt.Orientation.Vertical)
        workspace.addWidget(self.scene)
        # Wide analysis pages can scroll without pushing the setup editor off screen.
        analysis = W.QScrollArea()
        analysis.setAccessibleName('Analysis views')
        analysis.setWidgetResizable(True)
        analysis.setFrameShape(W.QFrame.Shape.NoFrame)
        analysis.setWidget(self.plots)
        workspace.addWidget(analysis)
        workspace.setSizes([290, 360])
        workspace.setChildrenCollapsible(False)
        main.addWidget(workspace)
        side = W.QGroupBox('Experiment setup  /  SI units')
        layout = W.QVBoxLayout(side)
        layout.addWidget(self.editor)
        main.addWidget(side)
        main.setSizes([890, 390])
        main.setStretchFactor(0, 1)
        main.setChildrenCollapsible(False)
        central = W.QWidget()
        stack = W.QVBoxLayout(central)
        stack.setContentsMargins(4, 2, 4, 2)
        stack.setSpacing(2)
        heading = W.QLabel(title)
        font = heading.font()
        font.setBold(True)
        heading.setFont(font)
        heading.setWordWrap(True)
        credits = W.QLabel('Sulaiman Shaikh, Lucas Ruth, and Ghazal Syed Karimi'
                           '  |  PHYS 3210: Mechanics I, Fall 2026\n'
                           'Created as a class project at Kennesaw State University.')
        credits.setWordWrap(True)
        stack.addWidget(heading)
        stack.addWidget(credits)
        stack.addWidget(main, 1)
        self.setCentralWidget(central)
        self.status = W.QLabel()
        self.status.setWordWrap(True)
        self.statusBar().addWidget(self.status, 1)
        self.choose_preset(PRESETS[0])
        self.selector.setFocus()

    @property
    def sim(self):
        return self.playback.sim

    def choose_preset(self, name):
        self.editor.load(*preset(name))
        self.apply(name=name)

    def apply(self, *, name='Custom'):
        try:
            cfg, ic, h, method = self.editor.build()
            with warnings.catch_warnings(record=True) as messages:
                warnings.simplefilter('always')
                sim = Simulator(cfg, ic, h, method)
            self.notice = '; '.join(str(w.message) for w in messages)
        except (ArithmeticError, ValueError, np.linalg.LinAlgError) as exc:
            self.editor.show_invalid(exc)
            return False
        self.response.configure(cfg, h)
        self.scene.configure(cfg)
        self.plots.configure(cfg, ic, h, method)
        self.applied = self.editor.snapshot()
        self.name = name
        self.selector.setPlaceholderText(name)
        self.selector.setCurrentIndex(self.selector.findText(name))
        self.editor.mark_applied()
        self.playback.set_sim(sim)
        return True

    def restart(self):
        self.response.configure(self.sim.config, self.sim.h)
        self.playback.restart()

    def excite(self, index, amplitude):
        if not 0 <= index < self.sim.config.n:
            return
        self.editor.restore(self.applied)
        draft = self.editor.snapshot()
        shape = self.plots.modes.phi[:, index]
        draft['fields']['x0'] = list(map(str, amplitude * shape / np.max(abs(shape))))
        draft['fields']['v0'] = ['0'] * len(shape)
        draft['toggles'].update(drive=False, damping=False)
        self.editor.restore(draft)
        self.apply(name=f'Conservative mode {index+1}')

    def render(self):
        sim = self.sim
        n = sim.config.n
        y = sim.y
        self.scene.render(sim.t, y[:n], y[n:2*n])
        self.plots.refresh(self.playback.history(), sim)
        state = self.playback.state
        self.run_action.setText('Pause' if state == 'running' else 'Run')
        self.step_action.setEnabled(state == 'paused')
        self.record_action.setText('Stop recording' if self.playback.recording else 'Record...')
        msg = (f'{state.upper()}   |   {sim.t:.3f} s   |   {sim.method.upper()}   |   h = {sim.h:g} s'
               f'   |   {self.playback.substeps} substeps   |   {self.name}')
        if self.playback.behind:
            msg += '   |   Behind real time'
        if self.notice:
            msg += '   |   ' + self.notice
        self.status.setText(msg)

    def error(self, message):
        self.notice = str(message)
        self.statusBar().showMessage(self.notice, 8000)

    def save_setup(self, path):
        path = Path(path)
        save_preset(path, self.sim)
        data = json.loads(path.read_text(encoding='utf-8'))
        data.update(editor=self.applied, experiment=self.name)
        path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n', encoding='utf-8')

    def load_setup(self, path):
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        reference = load_run(path, max_masses=8)
        previous = self.editor.snapshot()
        previous_status = self.editor.status.text()
        try:
            if 'editor' in data:
                self.editor.restore(data['editor'])
                cfg, ic, h, method = self.editor.build()
                # The effective preset is also readable by the headless experiment runner.
                if (h != reference.h or method != reference.method or
                        any(not np.allclose(getattr(cfg,k), getattr(reference.config,k), rtol=1e-14, atol=0)
                            for k in vars(cfg)) or not np.array_equal(ic.x0, reference.initial.x0) or
                        not np.array_equal(ic.v0, reference.initial.v0)):
                    raise ValueError('Saved editor and effective physics disagree')
            else:
                self.editor.load(reference.config, reference.initial, reference.h, reference.method)
            if not self.apply(name=str(data.get('experiment', Path(path).stem))):
                raise ValueError(self.editor.status.text())
        except Exception:
            self.editor.restore(previous)
            self.editor.status.setText(previous_status)
            raise

    def file_action(self, kind):
        if kind == 'record' and self.playback.recording:
            self.playback.stop_recording()
            self.render()
            return
        ext = 'json' if kind in ('save', 'load') else 'png' if kind in ('plot', 'screen') else 'csv'
        dialog = W.QFileDialog.getOpenFileName if kind == 'load' else W.QFileDialog.getSaveFileName
        path, _ = dialog(self, kind.title(), '' if kind == 'load' else f'oscillator-{kind}.{ext}', f'{ext.upper()} (*.{ext})')
        if not path:
            return
        try:
            if kind == 'load':
                self.load_setup(path)
                return
            if kind == 'save':
                self.save_setup(path)
                return
            if kind == 'plot':
                page = self.response if self.plots.currentWidget() is self.response else self.plots
                page.export_png(path)
            elif kind == 'screen':
                if not self.grab().save(path):
                    raise OSError('Could not write screenshot')
            elif kind == 'response':
                self.response.export_csv(path)
            elif kind == 'history':
                self.playback.export_csv(path)
            else:
                self.playback.record(path)
            self.save_setup(path+'.setup.json')
            self.render()
            self.statusBar().showMessage(f'{kind.title()}: {path}', 4000)
        except (ValueError, TypeError, OSError, KeyError, ArithmeticError, np.linalg.LinAlgError) as exc:
            self.error(exc)

    def help(self):
        W.QMessageBox.information(self, 'Using the laboratory',
            'Run or pause the applied experiment. Step advances exactly one solver step while paused. '
            'Physical edits take effect only with Apply + Restart. Scene overlays and plot choices never restart the model.\n\n'
            'Modes are the undamped natural frequencies; FFT shows frequencies present in the retained samples. '
            'The response curve is a particular solution. Measured sweep points require two settled fit windows.\n\n'
            'History keeps the latest 6,000 samples. Record streams every sample from now until stopped or restarted. '
            'Configuration and export use the applied settings, never pending edits.')

    def closeEvent(self, event):
        self.playback.timer.stop()
        self.playback.stop_recording()
        self.response.shutdown()
        super().closeEvent(event)
