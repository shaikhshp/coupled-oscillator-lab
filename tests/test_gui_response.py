"""Exercise actual queued delivery and shutdown without a display server."""

import csv
import os
from dataclasses import replace
from threading import Event
from time import monotonic, sleep

import numpy as np
import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PySide6')
pytest.importorskip('pyqtgraph')
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication

from oscillator_lab.gui import response
from oscillator_lab.physics.config import SystemConfig


@pytest.fixture
def panel():
    app = QApplication.instance() or QApplication([])
    widget = response.ResponsePanel()
    config = SystemConfig([1], [4], [], [2], [], [1], [0], 2)
    widget.configure(config, .04)
    yield widget
    widget.close()
    app.processEvents()


def wait_until(predicate):
    deadline = monotonic() + 10
    while not predicate():
        assert monotonic() < deadline, 'timed out waiting for queued delivery'
        QApplication.processEvents()
        sleep(.002)


def test_fit_signals_curves_and_exports(panel, tmp_path):
    panel.high.setValue(2)
    panel.samples.setValue(2)
    received = []
    panel.point_received.connect(lambda p: received.append((p.status, QThread.currentThread())))
    panel.start.click()
    wait_until(panel.start.isEnabled)
    assert received == [('static', panel.thread()), ('converged', panel.thread())]
    assert panel.progress.value() == 2
    assert 'complex displacement error' in panel.status.text()
    for amp, phase in panel.overlays:
        np.testing.assert_array_equal(amp.xData, [2])
        np.testing.assert_allclose(amp.yData, [.25], rtol=.001)
        np.testing.assert_allclose(phase.yData, [-np.pi/2], atol=.001)
    panel.toggles[0].click()
    assert not panel.overlays[0][0].isVisible() and panel.overlays[1][0].isVisible()
    assert not panel.plots[0].listDataItems()[0].isVisible()
    panel.export_csv(tmp_path / 'response.csv')
    with (tmp_path / 'response.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    static = next(r for r in rows if r['source'] == 'sweep' and r['channel'] == 'COM')
    assert float(static['real_m']) == .25 and np.isnan(float(static['phase_rad']))
    panel.export_png(tmp_path / 'response.png')
    assert (tmp_path / 'response.png').read_bytes().startswith(b'\x89PNG')


def test_singularity_and_nondecaying_are_not_fit_points(panel):
    panel.configure(replace(panel.config, b_ground=[0]), .02)
    panel.high.setValue(2)
    panel.samples.setValue(2)
    assert 'singular' in panel.theory.text()
    assert np.isnan(panel.response.amplitude[-1]).all()
    panel.start.click()
    wait_until(panel.start.isEnabled)
    assert panel.points[-1].status == 'nondecaying'
    assert panel.overlays[0][0].xData is None
    panel.low.setValue(2)
    assert not panel.start.isEnabled() and panel.response is None
    assert not panel.points


@pytest.mark.parametrize('action', ['cancel', 'reset', 'close'])
def test_inflight_results_cannot_outlive_generation(panel, monkeypatch, action):
    queued, stopped = Event(), Event()
    original = response.run_frequency_sweep

    def interrupted(config, grid, *, h, cancel):
        assert QThread.currentThread() != panel.thread()
        yield next(original(config, [0], h=h))  # queued, GUI hasn't dispatched it
        queued.set()
        deadline = monotonic() + 5
        while not cancel() and monotonic() < deadline:
            sleep(.001)
        if cancel():
            stopped.set()
        raise ValueError('late failure')

    monkeypatch.setattr(response, 'run_frequency_sweep', interrupted)
    received = []
    panel.point_received.connect(received.append)
    panel.start_sweep()
    assert queued.wait(2)
    if action == 'cancel':
        panel.stop.click()
    elif action == 'reset':
        panel.configure(replace(panel.config, drive_amplitude=[0]), .01)
        assert 'zero_drive' in panel.theory.text()
    else:
        thread = panel._thread
        panel.close()
        assert thread.isFinished()
        panel.shutdown()  # idempotent, no event loop needed for the join
    wait_until(lambda: panel._thread is None)
    QApplication.processEvents()
    assert stopped.is_set() and not received and not panel.points
    assert 'late failure' not in panel.status.text()
    assert panel.start.isEnabled() == (action != 'close')
