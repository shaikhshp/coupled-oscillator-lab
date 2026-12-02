"""Standalone scene checks: no main window, playback timer or pytest-qt."""

import os

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QPushButton

from oscillator_lab.gui.scene import COLORS, ScenePanel
from oscillator_lab.physics.config import SystemConfig


@pytest.fixture(scope='module')
def app():
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication.instance() or QApplication([])


@pytest.fixture
def panel(app):
    widget = ScenePanel()
    widget.configure(SystemConfig([1, 3], [2, 0], [4], [0, 1], [2], [2, 0], [0, 0], 1))
    yield widget
    widget.close()


def test_vectors_and_display_only_controls(panel):
    items = set(panel.scene.items())
    for box in panel.overlays.values():
        box.setChecked(True)
    x, v = np.array([.5, 0]), np.array([-1., 1.])
    panel.render(np.pi, x, v)
    # First mass: ground and link springs both restore; link damper pulls right.
    # Second mass: spring pulls right; ground and link dampers both pull left.
    for row, expected in zip(panel.arrows, [(-40, -32, -48, 64, -16, -16),
                                             (40, 0, 32, -80, -48, -16)]):
        for item, tip in zip(row, expected):
            assert item.isVisible() == bool(tip)
            if tip:
                assert item.path().elementAt(1).x == pytest.approx(tip)
    np.testing.assert_array_equal(x, [.5, 0])
    np.testing.assert_array_equal(v, [-1, 1])
    # Caller may immediately reuse its buffers. A paused redraw uses the snapshot.
    x[:] = v[:] = 0
    base = panel.equilibrium
    panel.scale.setValue(2)
    assert panel.bodies[0].x() == base[0]+100
    assert panel.com.x() == (base[0]+100 + 3*base[1])/4
    panel.show_com.setChecked(False)
    panel.overlays['Spring'].setChecked(False)
    assert not panel.com.isVisible() and not panel.arrows[0][2].isVisible()
    assert set(panel.scene.items()) == items
    assert [b.brush().color().name() for b in panel.bodies] == list(COLORS[:2])
    assert panel.bodies[0].rect().width() < panel.bodies[1].rect().width()


def test_reconfigure_and_internal_ground(panel):
    scene, view = panel.scene, panel.view
    panel.configure(SystemConfig([1]*3, [0, 2, 0], [0, 0], [0, 1, 0], [1, 0],
                                 [0]*3, [0]*3, 0))
    grounded = [e for e in panel.elements if e.neighbor is None]
    assert len(panel.elements) == 3 and len(grounded) == 2
    assert {e.mass for e in grounded} == {1}
    start = grounded[0].item.path()
    panel.render(1, [0, .1, 0], [0]*3)
    moved = grounded[0].item.path()
    assert moved.elementAt(0).x != start.elementAt(0).x
    assert moved.currentPosition() == start.currentPosition()
    panel.configure(SystemConfig([2], [0], [], [0], [], [0], [0], 0))
    assert panel.scene is scene and panel.view is view
    assert len(panel.bodies) == len(panel.arrows) == 1
    assert not panel.elements
    assert panel.com.x() == panel.bodies[0].x()


def test_camera_controls(panel, app):
    panel.resize(680, 360)
    panel.show()
    app.processEvents()
    fit_scale = panel.view.transform().m11()
    zoom = next(b for b in panel.findChildren(QPushButton) if b.accessibleName() == 'Zoom in')
    zoom.click()
    assert not panel.auto_fit.isChecked()
    assert panel.view.transform().m11() == pytest.approx(fit_scale * 1.25)
    panel.auto_fit.setChecked(True)
    assert panel.view.transform().m11() == pytest.approx(fit_scale)
