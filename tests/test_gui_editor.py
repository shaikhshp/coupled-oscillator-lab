import json
import os

import numpy as np
import pytest

pytest.importorskip('PySide6')
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QWidget

from oscillator_lab.gui.editor import ParameterPanel
from oscillator_lab.physics.config import InitialConditions, SystemConfig


@pytest.fixture(scope='module')
def app():
    if not (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY')):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication.instance() or QApplication([])


@pytest.fixture
def panel(app):
    widget = ParameterPanel()
    yield widget
    widget.close()


def test_load_edit_and_request(panel):
    config = SystemConfig([2, 3], [1, 4], [3], [.2, .5], [.7], [-1, 2], [np.pi/2, 0], 8)
    initial = InitialConditions([-1, 2], [3, -4])
    edits, requests = QSignalSpy(panel.edited), QSignalSpy(panel.applyRequested)
    panel.load(config, initial, .003, 'euler_cromer')
    assert edits.count() == requests.count() == 0
    phase = panel.tables['Masses'].cellWidget(4, 0)
    assert float(phase.text()) == 90
    phase.selectAll()
    QTest.keyClicks(phase, '-45')
    assert edits.count() > 0 and requests.count() == 0
    result, ic, h, method = panel.build()
    assert result.drive_phase[0] == pytest.approx(-np.pi/4)
    assert config.drive_phase[0] == np.pi/2
    assert result.drive_omega == 8 and (h, method) == (.003, 'euler_cromer')
    np.testing.assert_array_equal(ic.x0, [-1, 2])
    np.testing.assert_array_equal(ic.v0, [3, -4])
    assert panel.status.text() == 'Pending changes'
    panel.apply_button.click()
    assert requests.count() == 1
    panel.mark_applied()
    assert not panel.status.text()


def test_resize_and_boundaries(panel, app):
    host = QWidget()
    panel.setParent(host)
    panel.resize(400, 500)
    host.show()
    panel.count.setValue(8)
    app.processEvents()
    assert panel.width() == 400 and panel.height() == 500
    assert panel.rect().contains(panel.apply_button.geometry())
    assert panel.tables['Masses'].horizontalScrollBar().maximum() > 0
    assert panel.tables['Links'].columnCount() == 7
    for boundary, expected in [('Fixed-fixed', [9] + [0]*6 + [9]),
                               ('Fixed-free', [9] + [0]*7), ('Free-free', [0]*8)]:
        panel.boundary.setCurrentText(boundary)
        np.testing.assert_array_equal(panel.build()[0].k_ground, expected)
    panel.boundary.setCurrentText('Custom')
    panel.count.setValue(1)
    config, ic, _, _ = panel.build()
    assert config.n == 1 and config.k_link.size == config.c_link.size == 0
    assert ic.x0.tolist() == [.1] and not panel.tabs.isTabEnabled(1)
    panel.count.setValue(2)
    assert panel.build()[0].k_link.tolist() == [4]
    panel.setParent(None)
    host.close()


def test_retained_coefficients_roundtrip(panel):
    panel.tables['Links'].cellWidget(1, 0).setText('0.75')
    panel.boundary.setCurrentText('Fixed-free')
    for box in panel.toggles.values():
        box.click()
    draft = json.loads(json.dumps(panel.snapshot(), allow_nan=False))
    panel.count.setValue(6)
    edits = QSignalSpy(panel.edited)
    panel.restore(draft)
    assert edits.count() == 0 and panel.snapshot() == draft
    config = panel.build()[0]
    for key in ('k_link', 'k_ground', 'c_link', 'b_ground', 'drive_amplitude'):
        assert not getattr(config, key).any()
    panel.toggles['damping'].click()
    config = panel.build()[0]
    assert config.b_ground.tolist() == [.2, .2] and config.c_link.tolist() == [0]
    for key in ('ground', 'coupling', 'drive'):
        panel.toggles[key].click()
    config = panel.build()[0]
    assert config.k_ground.tolist() == [9, 0] and config.c_link.tolist() == [.75]
    assert config.k_link.tolist() == [4] and config.drive_amplitude.tolist() == [1, 0]


@pytest.mark.parametrize(('field', 'value'), [('mass', '0'), ('step', 'nan'),
                                             ('step', '-1'), ('omega', '-2'), ('mass', '-')])
def test_invalid_input_is_retained_not_applied(panel, field, value):
    widget = {'mass': panel.tables['Masses'].cellWidget(0, 0),
              'step': panel.h, 'omega': panel.omega}[field]
    widget.setText(value)
    panel.restore(json.loads(json.dumps(panel.snapshot(), allow_nan=False)))
    assert widget.text() == value
    with pytest.raises(ValueError):
        panel.build()
    requests = QSignalSpy(panel.applyRequested)
    panel.apply_button.click()
    assert requests.count() == 0 and panel.status.text()


def test_reject_malformed_restore_without_partial_changes(panel):
    before = panel.snapshot()
    bad = panel.snapshot()
    bad['fields']['c_link'] = []
    with pytest.raises(ValueError, match='c_link'):
        panel.restore(bad)
    assert panel.snapshot() == before
