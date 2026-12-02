"""Lifecycle regressions at the widget/controller boundary, using real Qt delivery."""
import os
from threading import Event
from time import monotonic, sleep

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from oscillator_lab.gui import response
from oscillator_lab.gui.editor import ParameterPanel
from oscillator_lab.gui.playback import Playback
from oscillator_lab.gui.plots import LabPlots
from oscillator_lab.physics.simulator import Simulator


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def test_shutdown_dispatches_events_while_worker_unwinds(app, monkeypatch):
    entered, heartbeat, responsive = Event(), Event(), Event()

    def sweep(*args, **kwargs):
        entered.set()
        if heartbeat.wait(1) and kwargs['cancel']():
            responsive.set()
        return iter(())

    monkeypatch.setattr(response, 'run_frequency_sweep', sweep)
    panel = response.ResponsePanel()
    panel.configure(ParameterPanel().build()[0], .005)
    panel.start.click()
    try:
        assert entered.wait(2)
        QTimer.singleShot(10, heartbeat.set)
        panel.shutdown()
        assert responsive.is_set()
        assert panel._thread is None and not panel.start.isEnabled()
    finally:
        heartbeat.set()
        panel.close()


def test_failed_recording_close_does_not_abort_restart(app):
    class BrokenStream:
        def close(self):
            raise OSError('flush failed')

    player = Playback(Simulator(*ParameterPanel().build()))
    player.toggle()
    player.toggle()
    player.step()
    errors = []
    player.failed.connect(errors.append)
    player._file = BrokenStream()
    player.restart()
    assert errors and 'flush failed' in errors[0]
    assert not player.recording and player.state == 'stopped'
    assert player.history()['t'].tolist() == [0.]


def test_cancel_then_relaunch_after_queued_failure(app, monkeypatch):
    panel = response.ResponsePanel()
    panel.configure(ParameterPanel().build()[0], .005)
    entered = Event()
    original = response.run_frequency_sweep

    def sweep(config, grid, *, h, cancel):
        yield next(original(config, [0], h=h))
        if not entered.is_set():
            entered.set()
            deadline = monotonic() + 2
            while not cancel() and monotonic() < deadline:
                sleep(.001)
            raise ValueError('obsolete failure')

    monkeypatch.setattr(response, 'run_frequency_sweep', sweep)
    try:
        for first in (True, False):
            panel.start.click()
            if first:
                assert entered.wait(2)
                panel.stop.click()
                assert not panel.start.isEnabled() and not panel.stop.isEnabled()
            deadline = monotonic() + 3
            while not panel.start.isEnabled():
                assert monotonic() < deadline
                app.processEvents()
                sleep(.001)
            assert panel.progress.value() == len(panel.points) == int(not first)
            assert 'obsolete failure' not in panel.status.text()
    finally:
        panel.shutdown()


def test_fft_restart_does_not_display_previous_run(app, monkeypatch):
    settings = ParameterPanel().build()
    player = Playback(Simulator(*settings))
    tabs = LabPlots()
    tabs.configure(*settings)
    player.toggle()
    player.toggle()
    for _ in range(32):
        player.step()
    monkeypatch.setattr('oscillator_lab.gui.plots.monotonic', lambda: 1.)
    fft = tabs.pages['FFT']
    tabs.refresh(player.history(), player.sim)
    tabs.setCurrentWidget(fft)
    assert fft.lines
    player.restart()
    tabs.refresh(player.history(), player.sim)
    assert not fft.lines
    tabs.close()
