"""Fixed-step playback contracts, including delivery by a real Qt timer."""

import csv
import os

import numpy as np
import pytest
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from oscillator_lab.gui import playback
from oscillator_lab.physics.config import InitialConditions, SystemConfig
from oscillator_lab.physics.simulator import Simulator


@pytest.fixture(scope='module')
def app():
    if not (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY')):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication.instance() or QApplication([])


@pytest.fixture
def player(app):
    # Force-free drift has exact x, v, COM, and energy at every sample.
    cfg = SystemConfig([2, 1], [0, 0], [0], [0, 0], [0], [0, 0], [0, 0], 0)
    sim = Simulator(cfg, InitialConditions([1, 0], [-1, 2]), h=1/128)
    return playback.Playback(sim)


def test_accumulator_and_controls(player, monkeypatch):
    p = player
    now = 0.
    monkeypatch.setattr(playback, 'monotonic', lambda: now)
    monkeypatch.setattr(p, '_max_steps', 3)
    h = p.sim.h
    assert p.state == 'stopped'
    p.step()
    p.toggle()
    p.step()
    assert p.sim.t == 0
    renders = []
    p.changed.connect(lambda: renders.append(p.substeps))
    now += h/2
    p.speed = 2
    now += 3*h
    p._tick()
    assert renders == [3] and p.behind
    p._tick()
    assert renders == [3, 3] and not p.behind
    now += h/4
    p._tick()
    assert renders[-1] == 1
    np.testing.assert_array_equal(p.history()['t'], np.arange(8)*h)

    now += 10*h
    p._tick()
    assert p.behind
    p.toggle()
    assert p.state == 'paused' and not p.behind
    now += 1000
    p.step()
    assert p.sim.t == 11*h
    p.toggle()
    p._tick()
    assert p.substeps == 0
    p.restart()
    assert p.state == 'stopped' and not p.timer.isActive()
    np.testing.assert_equal(p.history()['t'], [0])


def test_wall_budget(player, monkeypatch):
    times = iter([0., 1., 1.1])  # start, tick, first step completion
    monkeypatch.setattr(playback, 'monotonic', lambda: next(times))
    player.toggle()
    player._tick()
    assert player.substeps == 1 and player.behind
    player.toggle()


def test_ring_and_csv(player, tmp_path):
    p = player
    p.toggle()
    p.toggle()
    p.step()
    p.record(tmp_path/'all.csv')
    assert p.recording
    for _ in range(6002):
        p.step()
    p.stop_recording()
    assert not p.recording
    p.step()
    data = p.history()
    t = np.arange(5, 6005)*p.sim.h
    expected = dict(t=t, x=np.column_stack((1-t, 2*t)), v=[-1, 2], W=0, Q=0,
                    E=3, balance=0, T=3, V=0, P_drive=0, P_loss=0, T_cm=0,
                    T_internal=3, x_cm=2/3, v_cm=0, local=[1, 2], link=0)
    assert data.keys() == expected.keys()
    for k, value in expected.items():
        width = {'x': 2, 'v': 2, 'local': 2, 'link': 1}.get(k)
        shape = (6000,) if width is None else (6000, width)
        np.testing.assert_allclose(data[k], np.broadcast_to(value, shape), atol=1e-14)
    p.export_csv(tmp_path/'window.csv')
    with (tmp_path/'all.csv').open() as f, (tmp_path/'window.csv').open() as g:
        full, window = csv.reader(f), csv.reader(g)
        header = next(full)
        assert header == next(window)
        saved = np.asarray(list(full), dtype=float)
        retained = np.asarray(list(window), dtype=float)
    np.testing.assert_equal(saved[:, header.index('t [s]')], np.arange(1, 6004)*p.sim.h)
    np.testing.assert_equal(retained[:, header.index('t [s]')], t)
    np.testing.assert_equal(retained[:, header.index('x2 [m]')], 2*t)
    np.testing.assert_equal(saved[4:], retained[:-1])


def test_failure_and_replace(player, tmp_path, monkeypatch):
    p = player
    def fail():
        raise FloatingPointError('diverged')

    monkeypatch.setattr(p.sim, 'step', fail)
    errors = []
    p.failed.connect(errors.append)
    p.record(tmp_path/'run.csv')
    p.toggle()
    p.toggle()
    p.step()
    assert errors == ['diverged'] and p.state == 'stopped'
    assert not p.recording and not p.timer.isActive()
    cfg = SystemConfig([1], [1], [], [0], [], [0], [0], 0)
    sim = Simulator(cfg, InitialConditions([1], [0]))
    sim.step()
    p.set_sim(sim)
    assert p.sim is sim and sim.t == 0 and p.state == 'stopped'
    assert p.history()['link'].shape == (1, 0)


def test_real_timer(player):
    loop = QEventLoop()
    player.changed.connect(lambda: loop.quit() if player.sim.t > 0 else None)
    timeout = QTimer(loop)
    timeout.setSingleShot(True)
    timeout.timeout.connect(loop.quit)
    timeout.start(2000)
    player.toggle()
    loop.exec()
    player.toggle()
    assert player.state == 'paused' and player.sim.t > 0
    t = player.history()['t']
    np.testing.assert_array_equal(t, np.arange(len(t))*player.sim.h)
    assert t[-1] == player.sim.t
