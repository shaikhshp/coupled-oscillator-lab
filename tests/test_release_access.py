"""Release keyboard and compact-layout checks; also runnable on a native display."""
import os

import pytest

pytest.importorskip('PySide6')
pytest.importorskip('pyqtgraph')
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from PySide6.QtTest import QTest

from oscillator_lab.gui.main_window import MainWindow


@pytest.fixture
def window():
    if not (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY')):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    app = W.QApplication.instance() or W.QApplication([])
    w = MainWindow()
    yield w
    w.close()
    w.deleteLater()
    app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_release_keys(window):
    w = window
    w.show()
    assert QTest.qWaitForWindowActive(w)
    e = w.editor
    assert {a.text(): a.shortcut().toString() for a in w.toolbar.actions() if not a.shortcut().isEmpty()} == {
        'Run': 'F5', 'Step': 'F6', 'Restart': 'Ctrl+R', 'Save setup': 'Ctrl+S',
        'Load setup': 'Ctrl+O', 'Help': 'F1'}
    for widget, key in [(e.count, 'M'), (e.boundary, 'B'), (e.omega, 'D'),
                        (e.h, 'T'), (e.method, 'H')]:
        label = next(x for x in e.findChildren(W.QLabel) if x.buddy() is widget)
        assert widget.accessibleName() and G.QKeySequence.mnemonic(label.text()).toString() == 'Alt+' + key

    cell = e.tables['Masses'].cellWidget(0, 0)
    assert cell.accessibleName() == 'Mass 1, Mass (kg)'
    cell.setFocus()
    cell.selectAll()
    sim = w.sim
    QTest.keyClicks(cell, '2 e')
    QTest.keyClick(cell, C.Qt.Key.Key_Left)
    QTest.keyClick(cell, C.Qt.Key.Key_Backspace)
    QTest.keyClick(cell, C.Qt.Key.Key_Return)
    assert cell.text() == '2e' and e.status.text() == 'Pending changes' and w.sim is sim
    QTest.keySequence(cell, G.QKeySequence('Ctrl+Return'))
    QTest.qWait(150)  # QPushButton shortcuts animate before emitting clicked.
    assert e.status.text().startswith('Not applied:') and w.sim is sim
    QTest.keyClick(cell, C.Qt.Key.Key_End)
    QTest.keyClicks(cell, '0')
    QTest.keySequence(cell, G.QKeySequence('Ctrl+Return'))
    QTest.qWait(150)
    assert w.sim.config.masses[0] == 2 and not e.status.text()
    for state in ('running', 'paused'):
        QTest.keyClick(cell, C.Qt.Key.Key_F5)
        assert w.playback.state == state
    t = w.sim.t
    QTest.keyClick(cell, C.Qt.Key.Key_F6)
    assert w.sim.t == pytest.approx(t + w.sim.h)
    QTest.keySequence(cell, G.QKeySequence('Ctrl+R'))
    assert w.sim.t == 0 and w.playback.state == 'stopped'


@pytest.mark.parametrize('size', [(1366, 768), (800, 600)])
def test_release_layout(window, size):
    w = window
    assert C.QSize(*size).expandedTo(w.minimumSizeHint()) == C.QSize(*size)
    w.setFixedSize(*size)  # Tiling compositors need not honor a resize request.
    w.editor.count.setValue(8)
    w.show()
    assert QTest.qWaitForWindowExposed(w)
    W.QApplication.processEvents()
    assert w.size() == C.QSize(*size)
    credits = next(label for label in w.findChildren(W.QLabel) if 'Sulaiman Shaikh' in label.text())
    assert all(s in credits.text() for s in ('Lucas Ruth', 'Ghazal Syed Karimi',
               'PHYS 3210: Mechanics I, Fall 2026', 'Created as a class project at Kennesaw State University.'))
    assert credits.isVisible() and credits.height() >= credits.heightForWidth(credits.width())
    assert any(label.isVisible() and label.text() == w.windowTitle() for label in w.findChildren(W.QLabel))
    for widget in (w.selector, w.editor.apply_button, w.editor.status, w.scene, w.status):
        assert widget.isVisible() and w.rect().contains(
            C.QRect(widget.mapTo(w, C.QPoint()), widget.size()))
    scroll = w.plots.parentWidget().parentWidget()
    assert (scroll.horizontalScrollBar().maximum() > 0) == (size[0] == 800)
    if size[0] == 1366:
        assert all(w.toolbar.widgetForAction(a).isVisible() for a in w.toolbar.actions())
