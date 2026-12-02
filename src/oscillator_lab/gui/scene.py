"""Procedural, display-only view of a one-dimensional oscillator chain."""

from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QGraphicsPathItem, QGraphicsScene,
    QGraphicsSimpleTextItem, QGraphicsView, QGridLayout, QHBoxLayout,
    QLabel, QPushButton, QVBoxLayout, QWidget,
)

from oscillator_lab.physics.forces import force_breakdown

COLORS = ('#007b83', '#c66222', '#6257aa', '#298452', '#b24774', '#3570b0', '#84721f', '#a54541')
# Name, SI unit, key colour, scene units per SI unit. All force lanes share a scale.
VECTORS = (
    ('Velocity', 'm/s', '#006778', 40), ('Drive', 'N', '#a04500', 16),
    ('Spring', 'N', '#51458a', 16), ('Damping', 'N', '#226739', 16),
    ('Net', 'N', '#273c57', 16), ('Acceleration', 'm/s²', '#94325a', 16),
)


def _pen(color, width=1):
    return QPen(QColor(color), width)


def _arrow(length):
    p = QPainterPath(QPointF(0, 0))
    if length:
        tip = min(abs(length) / 2, 5)
        back = length - np.copysign(tip, length)
        p.lineTo(length, 0)
        p.lineTo(back, -tip / 2)
        p.moveTo(length, 0)
        p.lineTo(back, tip / 2)
    return p


@dataclass
class _Element:
    item: QGraphicsPathItem
    mass: int
    neighbor: int | None
    anchor: float
    lane: float
    spring: bool

    def update(self, centers):
        a = centers[self.mass]
        b = self.anchor if self.neighbor is None else centers[self.neighbor]
        d, y = b - a, self.lane
        p = QPainterPath(QPointF(a, 0))
        p.lineTo(a, y)
        if self.spring:
            p.lineTo(a + .15*d, y)
            for j in range(13):
                p.lineTo(a + (.2 + .05*j)*d, y + (5 if j % 2 else -5))
            p.lineTo(a + .85*d, y)
        else:
            p.lineTo(a + .4*d, y)
            p.lineTo(a + .4*d, y-5)
            p.lineTo(a + .65*d, y-5)
            p.moveTo(a + .4*d, y)
            p.lineTo(a + .4*d, y+5)
            p.lineTo(a + .65*d, y+5)
            p.moveTo(a + .55*d, y-4)
            p.lineTo(a + .55*d, y+4)
            p.moveTo(a + .55*d, y)
        p.lineTo(b, y)
        if self.neighbor is not None:
            p.lineTo(b, 0)
        self.item.setPath(p)


class _View(QGraphicsView):
    resized = Signal()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resized.emit()


class ScenePanel(QWidget):
    """Configure once per physical system; render snapshots on the GUI thread."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._snapshot = None
        self.scene = QGraphicsScene(self)
        self.view = _View(self.scene)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setAccessibleName('Oscillator chain schematic, positive direction right')
        self.view.setBackgroundBrush(QColor('#f8fafb'))
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        layout.addLayout(toolbar)
        self.scale = QDoubleSpinBox()
        self.scale.setRange(.1, 20)
        self.scale.setValue(1)
        self.scale.setSuffix('×')
        self.scale.setAccessibleName('Displacement exaggeration')
        self.scale.setToolTip('Display only: 100 scene units per metre at 1×')
        toolbar.addWidget(QLabel('Displacement'))
        toolbar.addWidget(self.scale)
        toolbar.addStretch()
        self.auto_fit = QCheckBox('Auto fit')
        self.auto_fit.setChecked(True)
        toolbar.addWidget(self.auto_fit)
        for text, factor in [('−', .8), ('+', 1.25)]:
            button = QPushButton(text)
            button.setFixedWidth(32)
            button.setAccessibleName('Zoom in' if factor > 1 else 'Zoom out')
            button.clicked.connect(lambda checked=False, f=factor: self._zoom(f))
            toolbar.addWidget(button)
        layout.addWidget(self.view, 1)
        key = QGridLayout()
        layout.addLayout(key)
        self.overlays = {}
        for i, (name, unit, color, gain) in enumerate(VECTORS):
            box = QCheckBox(f'{name} ({unit})')
            box.setStyleSheet(f'color: {color}; background-color: #f8fafb')
            box.setToolTip(f'{gain} scene units per {unit}; positive points right')
            box.setChecked(i < 2)
            box.toggled.connect(self._refresh)
            self.overlays[name] = box
            key.addWidget(box, i // 3, i % 3)
        self.show_com = QCheckBox('COM')
        self.show_com.setAccessibleName('Show center of mass')
        self.show_com.setChecked(True)
        key.addWidget(self.show_com, 0, 3)
        self.show_com.toggled.connect(self._refresh)
        self.scale.valueChanged.connect(self._refresh)
        self.auto_fit.toggled.connect(self._fit)
        self.view.resized.connect(self._fit)

    def _zoom(self, factor):
        self.auto_fit.setChecked(False)
        self.view.scale(factor, factor)

    def _fit(self):
        if self.auto_fit.isChecked() and self._snapshot is not None:
            self.view.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def _refresh(self):
        if self._snapshot is not None:
            self._draw(*self._snapshot)

    def configure(self, config):
        """Replace scene topology and display the equilibrium state at t=0."""
        self.config = config
        self.scene.clear()
        self.bodies, self.elements, self.arrows = [], [], []
        self.equilibrium = 150. * np.arange(1, config.n + 1)
        self.span = self.equilibrium[-1] + 150
        for i, (eq, mass) in enumerate(zip(self.equilibrium, config.masses)):
            ghost = self.scene.addLine(eq, -29, eq, 29, _pen('#8b9aa5'))
            ghost.setToolTip(f'Equilibrium of mass {i+1}')
            size = np.clip(38 * np.sqrt(mass), 26, 62)
            outline = '#953e00' if config.drive_amplitude[i] else '#344756'
            body = self.scene.addRect(-size/2, -17, size, 34, _pen(outline, 2),
                                      QBrush(QColor(COLORS[i % len(COLORS)])))
            body.setZValue(2)
            label = QGraphicsSimpleTextItem(f'm{i+1}', body)
            label.setBrush(QColor('white'))
            label.setPos(-label.boundingRect().center())
            self.bodies.append(body)
            row = []
            for _, _, color, _ in VECTORS:
                row.append(self.scene.addPath(QPainterPath(), _pen(color, 2)))
            self.arrows.append(row)

            # Grounded interior elements get a separate lane and a fixed local post.
            interior = 0 < i < config.n - 1
            anchor = eq - 64 if interior else (0 if i == 0 else self.span)
            ground_y = 38 if interior else -8
            if config.k_ground[i] or config.b_ground[i]:
                self.scene.addRect(anchor-3, ground_y-12, 6, 40, _pen('#455968'),
                                   QBrush(QColor('#96a7b2')))
            specs = [(config.k_ground[i], None, ground_y, True),
                     (config.b_ground[i], None, ground_y+17, False)]
            if i+1 < config.n:
                specs.extend([(config.k_link[i], i+1, -8, True),
                              (config.c_link[i], i+1, 9, False)])
            for coefficient, neighbor, lane, spring in specs:
                if coefficient:
                    item = self.scene.addPath(QPainterPath(), _pen('#425968' if spring else '#926633', 2))
                    item.setToolTip(f'{"Spring" if spring else "Dashpot"}: {coefficient:g} '
                                    f'{"N/m" if spring else "N s/m"}')
                    self.elements.append(_Element(item, i, neighbor, anchor, lane, spring))
        self.com = self.scene.addLine(0, -105, 0, -90, _pen('#283c50', 2))
        caption = QGraphicsSimpleTextItem('COM', self.com)
        caption.setPos(4, -108)
        self.render(0., np.zeros(config.n), np.zeros(config.n))
        self._fit()

    def render(self, t, x, v):
        """Display time (s), displacement (m) and velocity (m/s); never advance state."""
        forces = force_breakdown(t, x, v, self.config)
        self._snapshot = (np.array(x, copy=True), np.array(v, copy=True), forces)
        self._refresh()

    def _draw(self, x, v, forces):
        centers = self.equilibrium + 100 * self.scale.value() * x
        values = (v, forces.drive, forces.spring, forces.damping, forces.total, forces.acceleration)
        left, right = min(0., centers.min()-36), max(self.span, centers.max()+36)
        for i, (center, body) in enumerate(zip(centers, self.bodies)):
            body.setPos(center, 0)
            body.setToolTip(f'm{i+1}: {self.config.masses[i]:g} kg; x = {x[i]:+.4g} m; v = {v[i]:+.4g} m/s')
            for j, (name, unit, _, gain) in enumerate(VECTORS):
                item = self.arrows[i][j]
                value = values[j][i]
                visible = self.overlays[name].isChecked() and value != 0
                item.setVisible(bool(visible))
                if visible:
                    length = gain * value
                    item.setPath(_arrow(length))
                    item.setPos(center, -34 - j*10)
                    item.setToolTip(f'm{i+1} {name}: {value:+.4g} {unit}')
                    left, right = min(left, center+length), max(right, center+length)
        for element in self.elements:
            element.update(centers)
        self.com.setX(np.average(centers, weights=self.config.masses))
        self.com.setToolTip(f'COM displacement: {np.average(x, weights=self.config.masses):+.4g} m')
        self.com.setVisible(self.show_com.isChecked())
        bounds = QRectF(left-20, -120, right-left+65, 194)
        if bounds != self.scene.sceneRect():
            self.scene.setSceneRect(bounds)
            self._fit()
