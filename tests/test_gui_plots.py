"""Widget tests with no dependency on the main window, timer or pytest-qt."""

import os

import numpy as np
import pytest
from PySide6 import QtWidgets as W
from PySide6.QtGui import QImage

from oscillator_lab.gui import plots
from oscillator_lab.physics.config import InitialConditions, SystemConfig


@pytest.fixture(scope='module')
def app():
    if not (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY')):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return W.QApplication.instance() or W.QApplication([])


@pytest.fixture
def lab(app):
    tabs = plots.LabPlots()
    config = SystemConfig([1, 1], [9, 9], [4], [0, 0], [0], [0, 0], [0, 0], 0)
    tabs.configure(config, InitialConditions([.1, 0], [0, 0]), .01, 'rk4')
    tabs.resize(800, 500)
    tabs.show()
    app.processEvents()
    yield tabs
    tabs.close()
    tabs.deleteLater()


@pytest.fixture
def history():
    t = np.arange(2000)*.01
    x1 = .1*np.cos(2*np.pi*t)
    v1 = -.2*np.pi*np.sin(2*np.pi*t)
    data = {k: np.zeros_like(t) for k in ('W', 'Q', 'E', 'balance', 'T', 'V', 'P_drive',
                                           'P_loss', 'T_cm', 'T_internal')}
    data.update(t=t, x=np.column_stack((x1, 0*x1)), v=np.column_stack((v1, 0*v1)),
                local=np.zeros((len(t), 2)), link=np.zeros((len(t), 1)), x_cm=x1/2, v_cm=v1/2)
    return data


def test_live_views_and_external_page(lab, history, monkeypatch, tmp_path):
    monkeypatch.setattr(plots, 'normal_modes', lambda *_: pytest.fail('Unexpected eigensolve'))
    p = lab.pages['Time']
    lab.refresh(history, None)
    line = p.lines['m1']
    cutoff = history['t'][-1] - 15
    np.testing.assert_equal(line.xData, history['t'][history['t'] >= cutoff])
    p.interval.setCurrentText('Full history')
    p.view.setCurrentText('Velocity')
    np.testing.assert_equal(line.yData, history['v'][:, 0])
    p.checks[1].setChecked(False)
    assert set(p.lines) == {'m1', 'COM'}
    assert len(p.plot.listDataItems()) == 2
    phase = lab.pages['Phase']
    lab.setCurrentWidget(phase)
    phase.interval.setCurrentText('Full history')
    np.testing.assert_equal(phase.lines['COM'].getData(), (history['x_cm'], history['v_cm']))
    lab.export_png(tmp_path/'phase.png')
    assert not QImage(str(tmp_path/'phase.png')).isNull()
    extra = W.QWidget()
    lab.insertTab(0, extra, 'Response')
    lab.setCurrentWidget(extra)
    lab.refresh({}, None)  # external page must not consult the history
    lab.refresh(history, None)
    lab.setCurrentWidget(p)
    assert p.lines['m1'] is line


def test_mode_projection_excitation_and_restart(lab, history):
    p = lab.pages['Modes']
    lab.refresh(history, None)
    lab.setCurrentWidget(p)
    p.interval.setCurrentText('Full history')
    assert float(lab.table.item(1, 0).text()) == pytest.approx(np.sqrt(17))
    lab.table.setCurrentCell(1, 0)
    received = []
    lab.exciteRequested.connect(lambda j, a: received.append((j, a)))
    lab.excite.click()
    assert received == [(1, .1)]
    p.view.setCurrentText('Modal energy')
    assert p.lines['Mode 2'].yData[0] == pytest.approx(.0425)
    p.view.setCurrentText('Coordinate')
    assert abs(p.lines['Mode 2'].yData[0]) == pytest.approx(.1/np.sqrt(2))
    lab.configure(SystemConfig([1], [0], [], [0], [], [0], [0], 0),
                  InitialConditions([0], [1]), .01, 'euler_cromer')
    assert lab.table.rowCount() == 1 and float(lab.table.item(0, 0).text()) == 0
    assert not p.lines
    assert len(lab.pages['FFT'].checks) == 2


def test_fft_throttle_units_and_invalid_times(lab, history, monkeypatch):
    monkeypatch.setattr(plots, 'monotonic', lambda: 20.)
    lab.refresh(history, None)
    p = lab.pages['FFT']
    lab.setCurrentWidget(p)
    p.interval.setCurrentText('Full history')
    p.view.setCurrentText('rad/s')
    f, a = p.lines['COM'].getData()
    assert f[a.argmax()] == pytest.approx(2*np.pi)
    assert a.max() == pytest.approx(.05)
    bad = dict(history, t=history['t'].copy())
    bad['t'][100] += .001
    lab.refresh(bad, None)
    assert 'Nyquist' in p.status.text()  # throttled
    monkeypatch.setattr(plots, 'monotonic', lambda: 20.3)
    lab.refresh(bad, None)
    assert 'uniform' in p.status.text() and not p.lines


def test_energy_and_diagnostics(lab, history):
    lab.refresh(history, None)
    p = lab.pages['Energy']
    lab.setCurrentWidget(p)
    p.view.setCurrentText('Local and link')
    assert set(p.lines) == {'local 1', 'local 2', 'link 1'}
    p.view.setCurrentText('Power')
    assert p.axes[-1] == 'W' and set(p.lines) == {'P_drive', 'P_loss'}
    d = lab.pages['Diagnostics']
    lab.setCurrentWidget(d)
    assert 'rk4' in d.status.text() and '0.01 s' in d.status.text()
    with pytest.warns(RuntimeWarning, match='Forward Euler'):
        lab.benchmark.click()
    report = lab.result.text()
    assert 'euler_cromer:' in report
    assert float(report.split('rk4:')[1].split()[-1]) == pytest.approx(4, abs=.1)
