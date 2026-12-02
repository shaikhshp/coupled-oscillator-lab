"""Exercise the desktop controller through its actual Qt controls."""
import csv
import json
import os
import sys
from time import monotonic

import numpy as np
import pytest

pytest.importorskip('PySide6')
pytest.importorskip('pyqtgraph')
from PySide6 import QtCore, QtGui, QtWidgets as W
from PySide6.QtTest import QTest

from oscillator_lab.gui.main_window import MainWindow


@pytest.fixture(scope='module')
def app():
    if not (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY')):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return W.QApplication.instance() or W.QApplication([])


@pytest.fixture
def window(app, monkeypatch):
    errors = []
    monkeypatch.setattr(sys, 'excepthook', lambda typ, exc, tb: errors.append(exc.with_traceback(tb)))
    w = MainWindow()
    w.show()
    app.processEvents()
    yield w
    w.close()
    w.deleteLater()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    if errors:
        raise errors[0]


def action(container, label):
    return next(a for a in container.actions() if a.text() == label)


def start(w):
    w.run_action.trigger()
    deadline = monotonic() + 3
    while not w.sim.t and monotonic() < deadline:
        QTest.qWait(10)
    assert w.sim.t > 0 and w.run_action.text() == 'Pause'
    assert not w.step_action.isEnabled()


def test_playback_and_invalid_apply(window):
    w = window
    sim = w.sim
    initial = sim.y.copy()
    start(w)
    before = w.playback.history()['t']
    w.editor.tables['Masses'].cellWidget(0, 0).setText('0')
    w.editor.apply_button.click()
    assert w.editor.status.text() not in ('', 'Pending changes')
    assert w.sim is sim and w.playback.timer.isActive()
    np.testing.assert_array_equal(w.playback.history()['t'], before)
    w.run_action.trigger()
    assert w.playback.state == 'paused' and w.step_action.isEnabled()
    t = sim.t
    QTest.qWait(35)
    assert sim.t == t
    w.step_action.trigger()
    assert sim.t == pytest.approx(t + sim.h)
    action(w.toolbar, 'Restart').trigger()
    assert w.playback.state == 'stopped' and w.run_action.text() == 'Run'
    np.testing.assert_array_equal(w.sim.y, initial)
    np.testing.assert_array_equal(w.playback.history()['t'], [0])


def test_visual_and_physical_toggles(window):
    w = window
    start(w)
    w.run_action.trigger()
    sim = w.sim
    state, times = sim.y.copy(), w.playback.history()['t']
    visible = w.scene.com.isVisible()
    w.scene.show_com.click()
    assert w.scene.com.isVisible() != visible
    assert not w.editor.status.text()
    w.editor.toggles['drive'].click()
    assert w.editor.status.text() and w.sim is sim
    np.testing.assert_array_equal(sim.config.drive_amplitude, [1, 0])
    np.testing.assert_array_equal(sim.y, state)
    np.testing.assert_array_equal(w.playback.history()['t'], times)
    w.editor.apply_button.click()
    np.testing.assert_array_equal(w.sim.config.drive_amplitude, [0, 0])
    np.testing.assert_array_equal(w.playback.history()['t'], [0])
    w.editor.toggles['drive'].click()
    w.editor.apply_button.click()
    np.testing.assert_array_equal(w.sim.config.drive_amplitude, [1, 0])


def test_mode_excitation(window):
    w = window
    w.plots.setCurrentWidget(w.plots.pages['Modes'])
    w.plots.table.setCurrentCell(1, 0)
    w.plots.amplitude.setValue(.23)
    w.plots.excite.click()
    x1, x2 = w.sim.y[:2]
    assert abs(x1) == pytest.approx(.23) and x1 == pytest.approx(-x2)
    np.testing.assert_array_equal(w.sim.y[2:], np.zeros(4))
    assert not w.sim.config.b_ground.any() and not w.sim.config.drive_amplitude.any()
    assert w.sim.t == 0 and w.playback.state == 'stopped'


def test_topology_and_tab_switches(window, app):
    w = window
    tabs = w.plots
    assert {tabs.tabText(i) for i in range(tabs.count())} == {
        'Time', 'Energy', 'Phase', 'Modes', 'Response', 'FFT', 'Diagnostics'}
    for n in (2, 8, 1, 3, 2):
        w.editor.count.setValue(n)
        w.editor.apply_button.click()
        assert len(w.scene.bodies) == tabs.table.rowCount() == w.sim.config.n == n
        assert w.response.names == [f'Mass {j+1}' for j in range(n)] + ['COM']
        assert w.playback.history()['link'].shape == (1, n-1)
        w.run_action.trigger()
        w.run_action.trigger()
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i)
            w.step_action.trigger()
            app.processEvents()
            assert tabs.currentWidget().isVisible()
            assert w.sim.t == pytest.approx((i+1)*w.sim.h)
            assert tabs.history['x'].shape == (i+2, n)


@pytest.mark.parametrize('with_editor', [False, True], ids=['physical', 'editor'])
def test_setup_round_trip(window, tmp_path, with_editor):
    w = window
    path = tmp_path / 'setup.json'
    w.editor.count.setValue(3)
    w.editor.tables['Masses'].cellWidget(0, 1).setText('2.75')
    w.editor.h.setText('.004')
    w.editor.toggles['damping'].click()
    w.editor.apply_button.click()
    applied = w.editor.snapshot()
    w.editor.h.setText('.123')  # Save the applied setup, not this edit.
    w.save_setup(path)
    data = json.loads(path.read_text())
    assert data['editor'] == applied
    if not with_editor:
        del data['editor']
        path.write_text(json.dumps(data))
    w.choose_preset('At rest')
    w.load_setup(path)
    assert w.sim.h == .004 and w.sim.t == 0
    np.testing.assert_array_equal(w.sim.config.masses, [1, 2.75, 1])
    np.testing.assert_array_equal(w.sim.config.b_ground, [0, 0, 0])
    assert w.editor.count.value() == len(w.scene.bodies) == 3
    if with_editor:
        assert w.editor.snapshot() == applied
        w.editor.toggles['damping'].click()
        w.editor.apply_button.click()
        assert w.sim.config.b_ground[0] == .2


@pytest.mark.parametrize('bad', ['syntax', 'schema', 'mismatch', 'non-object'])
def test_invalid_file_preserves_run(window, tmp_path, monkeypatch, bad):
    w = window
    path = tmp_path / 'invalid.json'
    w.save_setup(path)
    data = json.loads(path.read_text())
    if bad == 'schema':
        data['schema_version'] = 999
    elif bad == 'mismatch':
        data['system']['masses'][0] = 2
    elif bad == 'non-object':
        data = []
    path.write_text('{' if bad == 'syntax' else json.dumps(data))
    monkeypatch.setattr(W.QFileDialog, 'getOpenFileName', lambda *args: (str(path), ''))
    start(w)
    sim, times = w.sim, w.playback.history()['t']
    w.editor.h.setText('.009')
    draft = w.editor.snapshot()
    action(w.toolbar, 'Load setup').trigger()
    assert w.sim is sim and w.playback.timer.isActive() and w.playback.state == 'running'
    np.testing.assert_array_equal(w.playback.history()['t'], times)
    assert w.editor.snapshot() == draft
    assert w.statusBar().currentMessage()


def test_exports(window, tmp_path, monkeypatch):
    w = window
    menu = next(b.menu() for b in w.toolbar.findChildren(W.QToolButton) if b.text() == 'Export')
    start(w)
    w.run_action.trigger()
    monkeypatch.setattr(W.QFileDialog, 'getSaveFileName', lambda *args: (str(path), ''))
    for label, name in [('Retained trajectory (CSV)', 'history.csv'),
                        ('Response table (CSV)', 'response.csv'),
                        ('Current analysis view (PNG)', 'time.png'),
                        ('Current analysis view (PNG)', 'response.png'),
                        ('Application screenshot (PNG)', 'screen.png'),
                        ('Record...', 'record.csv')]:
        path = tmp_path / name
        if name == 'response.png':
            w.plots.setCurrentWidget(w.response)
        if name == 'record.csv':
            t = w.sim.t
            w.record_action.trigger()
            w.step_action.trigger()
            w.record_action.trigger()
        else:
            action(menu, label).trigger()
        assert json.loads((tmp_path / (name+'.setup.json')).read_text())['editor'] == w.applied
        if path.suffix == '.png':
            assert not QtGui.QImage(str(path)).isNull()
            continue
        with path.open(newline='') as stream:
            rows = list(csv.DictReader(stream))
        if name == 'response.csv':
            sweep = json.loads((tmp_path / (name+'.sweep.json')).read_text())
            assert sweep['initial']['x0'] == [0., 0.] and sweep['numerics']['method'] == 'rk4'
            assert sweep['sweep_state'] == 'not_started' and sweep['processed_points'] == 0
            assert {r['channel'] for r in rows} == {'Mass 1', 'Mass 2', 'COM'}
            assert all(r['source'] == 'analytic' for r in rows)
        else:
            expected = [t, t+w.sim.h] if name == 'record.csv' else w.playback.history()['t']
            np.testing.assert_allclose([float(r['t [s]']) for r in rows], expected)


def test_excessive_desktop_count_is_rejected_before_matrix_allocation(window, tmp_path, monkeypatch):
    from oscillator_lab import headless
    path = tmp_path / 'large.json'
    window.save_setup(path)
    data = json.loads(path.read_text())
    data['system']['masses'] = [1.]*1000
    path.write_text(json.dumps(data))
    monkeypatch.setattr(headless, 'Simulator', lambda *a, **kw: pytest.fail('solver allocated'))
    sim = window.sim
    with pytest.raises(ValueError, match='supports 1 to 8'):
        window.load_setup(path)
    assert window.sim is sim
