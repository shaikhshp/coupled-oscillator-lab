"""Run from a desktop session: .venv/bin/python scripts/capture_desktop.py"""

import math
import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt, qVersion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from oscillator_lab.gui.main_window import MainWindow


def wait_for(predicate, description, timeout=30):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= deadline:
            raise RuntimeError(f'Timed out waiting for {description}')
        QTest.qWait(20)


def main():
    app = QApplication(sys.argv)
    backend = app.platformName()
    if backend not in {'wayland', 'wayland-egl', 'xcb', 'windows', 'cocoa'}:
        raise RuntimeError(f'Native desktop required, got {backend!r}')
    window = MainWindow()
    output = Path(__file__).resolve().parents[1] / 'docs' / 'screenshots'

    def toolbar_click(action):
        button = window.toolbar.widgetForAction(action)
        if not button.isVisible() or not button.isEnabled():
            raise RuntimeError(f'Toolbar control unavailable: {action.text()}')
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)

    def capture(name):
        QTest.qWait(150)  # Allow pending scene layout, axis ranges and paints to settle.
        if not window.windowHandle().isExposed():
            raise RuntimeError('MainWindow is not exposed')
        image = window.grab()
        if image.isNull() or not image.save(str(output / name)):
            raise RuntimeError(f'Failed to save {name}')
        print(f'{name}: {image.width()}x{image.height()} px | {window.status.text()}')

    def play_until(seconds):
        toolbar_click(window.run_action)
        wait_for(lambda: window.sim.t >= seconds, 'playback')
        toolbar_click(window.run_action)
        paused = window.sim.t
        QTest.qWait(100)
        if window.playback.state != 'paused' or window.sim.t != paused:
            raise RuntimeError('Pause did not freeze playback')

    window.showMaximized()
    try:
        if not QTest.qWaitForWindowExposed(window, 5000):
            raise RuntimeError('Desktop did not expose MainWindow')
        print(f'{sys.platform}, Qt {qVersion()}, {backend}, screen {window.screen().name()}')
        output.mkdir(exist_ok=True)
        window.speed.setCurrentIndex(window.speed.findData(2.0))
        play_until(9)
        before = window.sim.t
        toolbar_click(window.step_action)
        if not math.isclose(window.sim.t - before, window.sim.h):
            raise RuntimeError('Step did not advance by one solver timestep')
        capture('two-mass-time.png')
        window.plots.setCurrentWidget(window.plots.pages['Energy'])
        capture('two-mass-energy.png')

        panel = window.response
        window.plots.setCurrentWidget(panel)
        panel.low.setValue(2.5)
        panel.high.setValue(4.5)
        panel.samples.setValue(5)
        QTest.mouseClick(panel.start, Qt.MouseButton.LeftButton)
        wait_for(panel.start.isEnabled, 'sweep worker completion', 180)
        print(panel.status.text())
        if len(panel.points) != 5 or not any(p.status == 'converged' for p in panel.points):
            raise RuntimeError('Sweep did not produce a complete grid with real fits')
        capture('two-mass-response.png')

        toolbar_click(next(a for a in window.toolbar.actions() if a.text() == 'Restart'))
        if window.sim.t != 0:
            raise RuntimeError('Restart did not reset the clock')
        window.selector.setFocus()
        QTest.keyClick(window.selector, Qt.Key.Key_End)
        if window.sim.config.n != 4:
            raise RuntimeError('Toolbar preset did not apply the four-mass chain')
        window.plots.setCurrentWidget(window.plots.pages['Time'])
        play_until(8)
        capture('four-mass-time.png')
        toolbar_click(window.run_action)  # Close during playback to exercise timer cleanup.
    finally:
        window.close()
        app.processEvents()
        if window.isVisible() or window.playback.timer.isActive():
            raise RuntimeError('MainWindow did not close cleanly')


if __name__ == '__main__':
    main()
