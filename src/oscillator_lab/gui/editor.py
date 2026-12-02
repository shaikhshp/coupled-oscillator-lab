"""Draft-only Qt editor for an oscillator chain. No simulation state lives here."""

from math import degrees, isfinite, radians

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QTableWidget, QTabWidget, QVBoxLayout, QWidget,
)

from ..physics.config import InitialConditions, SystemConfig


# Field, row label (SI except phase), default for an added mass/link.
_PAGES = {
    'Masses': [('masses', 'Mass (kg)', '1'), ('k_ground', 'Ground k (N/m)', '9'),
               ('b_ground', 'Ground b (N s/m)', '0.2'),
               ('drive_amplitude', 'Drive (N)', '0'), ('phase_deg', 'Phase (deg)', '0')],
    'Links': [('k_link', 'Link k (N/m)', '4'), ('c_link', 'Link c (N s/m)', '0')],
    'Initial': [('x0', 'Position (m)', '0'), ('v0', 'Velocity (m/s)', '0')],
}
_BOUNDARIES = ('Custom', 'Fixed-fixed', 'Fixed-free', 'Free-free')
_METHODS = ('rk4', 'euler', 'euler_cromer')


def _number(text, label):
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f'{label}: enter a number') from None
    if not isfinite(value):
        raise ValueError(f'{label} must be finite')
    return value


class ParameterPanel(QWidget):
    applyRequested = Signal()
    edited = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        controls = QGridLayout()
        layout.addLayout(controls)
        self.count = QSpinBox()
        self.count.setRange(1, 8)
        self.boundary = QComboBox()
        self.boundary.addItems(_BOUNDARIES)
        self.omega = QLineEdit()
        self.h = QLineEdit()
        self.method = QComboBox()
        self.method.addItems(_METHODS)
        for i, (label, widget) in enumerate([
            ('&Masses', self.count), ('&Boundary', self.boundary),
            ('&Drive (rad/s)', self.omega), ('S&tep (s)', self.h), ('Met&hod', self.method),
        ]):
            caption = QLabel(label)
            caption.setBuddy(widget)
            widget.setAccessibleName(label.replace('&', ''))
            controls.addWidget(caption, i // 2, 2 * (i % 2))
            controls.addWidget(widget, i // 2, 2 * (i % 2) + 1)

        self.toggles = {}
        switches = QGridLayout()
        layout.addLayout(switches)
        for i, (key, label) in enumerate([
            ('ground', 'Ground springs'), ('coupling', 'Coupling'),
            ('damping', 'Damping'), ('drive', 'Drive'),
        ]):
            box = self.toggles[key] = QCheckBox(label)
            switches.addWidget(box, i // 2, i % 2)
            box.toggled.connect(self._changed)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.tables = {}
        for title, fields in _PAGES.items():
            table = self.tables[title] = QTableWidget(len(fields), 0)
            table.setAccessibleName(f'{title} parameters')
            table.setVerticalHeaderLabels([label for _, label, _ in fields])
            table.horizontalHeader().setDefaultSectionSize(94)
            self.tabs.addTab(table, title)

        footer = QHBoxLayout()
        layout.addLayout(footer)
        self.status = QLabel()
        self.status.setToolTip('Pending changes affect only the draft until Apply + Restart succeeds.')
        self.status.setWordWrap(True)
        footer.addWidget(self.status, 1)
        self.apply_button = QPushButton('Apply + Restart')
        self.apply_button.setShortcut('Ctrl+Return')
        self.apply_button.setToolTip('Validate the draft and restart at t = 0 (Ctrl+Return)')
        footer.addWidget(self.apply_button)
        self.apply_button.clicked.connect(self._request)
        self.count.valueChanged.connect(self._resize)
        self.omega.textChanged.connect(self._changed)
        self.h.textChanged.connect(self._changed)
        self.method.currentTextChanged.connect(self._changed)
        self.boundary.currentTextChanged.connect(self._changed)
        self.load(SystemConfig([1, 1], [9, 9], [4], [.2, .2], [0], [1, 0], [0, 0], 3),
                  InitialConditions([.1, 0], [0, 0]), .005, 'rk4')

    def _resize(self, n):
        for title, fields in _PAGES.items():
            table = self.tables[title]
            old = table.columnCount()
            size = n - (title == 'Links')
            table.setColumnCount(size)
            table.setHorizontalHeaderLabels([
                f'{i+1}-{i+2}' if title == 'Links' else f'Mass {i+1}' for i in range(size)])
            for col in range(old, size):
                for row, (key, label, default) in enumerate(fields):
                    cell = QLineEdit(default)
                    cell.setAccessibleName(f'{table.horizontalHeaderItem(col).text()}, {label}')
                    cell.setObjectName(f'{key}_{col+1}')
                    table.setCellWidget(row, col, cell)
                    cell.textChanged.connect(self._changed)
        self.tabs.setTabEnabled(1, n > 1)
        self._changed()

    def _changed(self):
        if not self.signalsBlocked():
            self.status.setText('Pending changes')
            self.edited.emit()

    def mark_applied(self):
        """Owner acknowledgement after successfully replacing the run."""
        self.status.clear()

    def _request(self):
        try:
            self.build()
        except ValueError as exc:
            self.show_invalid(exc)
            return
        self.applyRequested.emit()

    def show_invalid(self, error):
        self.status.setText(f'Not applied: {error}')

    def snapshot(self):
        """Capture exact draft strings, even when they are not yet valid numbers."""
        fields = {}
        for title, rows in _PAGES.items():
            table = self.tables[title]
            for row, (key, _, _) in enumerate(rows):
                fields[key] = [table.cellWidget(row, i).text() for i in range(table.columnCount())]
        return dict(fields=fields, omega=self.omega.text(), h=self.h.text(),
                    method=self.method.currentText(), boundary=self.boundary.currentText(),
                    toggles={k: box.isChecked() for k, box in self.toggles.items()})

    def restore(self, snapshot):
        """Replace the draft silently; reject malformed structure before touching widgets."""
        try:
            fields = snapshot['fields']
            n = len(fields['masses'])
            if not 1 <= n <= 8:
                raise ValueError('Expected 1-8 masses')
            for title, rows in _PAGES.items():
                for key, _, _ in rows:
                    values = fields[key]
                    if not isinstance(values, list) or len(values) != n - (title == 'Links') or not all(
                            isinstance(v, str) for v in values):
                        raise ValueError(f'Invalid draft field: {key}')
            if (snapshot['method'] not in _METHODS or snapshot['boundary'] not in _BOUNDARIES
                    or not all(isinstance(snapshot[k], str) for k in ('omega', 'h'))
                    or not all(isinstance(snapshot['toggles'][k], bool) for k in self.toggles)):
                raise ValueError('Invalid draft settings')
        except (KeyError, TypeError) as exc:
            raise ValueError('Incomplete draft snapshot') from exc

        with QSignalBlocker(self):
            with QSignalBlocker(self.count):
                self.count.setValue(n)
            self._resize(n)
            for title, rows in _PAGES.items():
                for row, (key, _, _) in enumerate(rows):
                    for i, text in enumerate(fields[key]):
                        self.tables[title].cellWidget(row, i).setText(text)
            self.omega.setText(snapshot['omega'])
            self.h.setText(snapshot['h'])
            self.method.setCurrentText(snapshot['method'])
            self.boundary.setCurrentText(snapshot['boundary'])
            for k, box in self.toggles.items():
                box.setChecked(snapshot['toggles'][k])
        self.mark_applied()

    def load(self, config: SystemConfig, initial: InitialConditions, h, method):
        """Load a plain run with no masking; arbitrary ground springs are preserved."""
        fields = {}
        for rows in _PAGES.values():
            for key, _, _ in rows:
                if key == 'phase_deg':
                    values = map(degrees, config.drive_phase)
                elif key in ('x0', 'v0'):
                    values = getattr(initial, key)
                else:
                    values = getattr(config, key)
                fields[key] = list(map(str, values))
        self.restore(dict(fields=fields, omega=str(config.drive_omega), h=str(h), method=method,
                          boundary='Custom', toggles=dict.fromkeys(self.toggles, True)))

    def build(self) -> tuple[SystemConfig, InitialConditions, float, str]:
        """Validate all retained inputs, then return the effective SI run settings."""
        draft = self.snapshot()
        f = {k: [_number(text, f'{k}[{i+1}]') for i, text in enumerate(values)]
             for k, values in draft['fields'].items()}
        initial = InitialConditions(f.pop('x0'), f.pop('v0'))
        f['drive_phase'] = list(map(radians, f.pop('phase_deg')))
        f['drive_omega'] = _number(draft['omega'], 'Drive frequency')
        h = _number(draft['h'], 'Step')
        if h <= 0:
            raise ValueError('Step must be positive')
        # Validate before masking so disabled coefficients cannot hide bad values.
        config = SystemConfig(**f)
        on = draft['toggles']
        boundary = draft['boundary']
        for i in range(config.n):
            anchored = (boundary == 'Custom' or (i == 0 and boundary != 'Free-free')
                        or (i == config.n - 1 and boundary == 'Fixed-fixed'))
            if not on['ground'] or not anchored:
                f['k_ground'][i] = 0
        for key, enabled in [('k_link', on['coupling']), ('b_ground', on['damping']),
                             ('c_link', on['coupling'] and on['damping']),
                             ('drive_amplitude', on['drive'])]:
            if not enabled:
                f[key] = [0] * len(f[key])
        return SystemConfig(**f), initial, h, draft['method']
