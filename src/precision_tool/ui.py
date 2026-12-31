"""The tool window. Talks to Maya only through the controller it is given."""
from . import core
from .qt import QtCore, QtWidgets

KIND_TITLES = {
    core.VERTEX: 'Vertices',
    core.EDGE: 'Edges',
    core.FACE: 'Faces',
    core.VERTEX_FACE: 'Vertex faces',
}

FIELD_TITLES = {
    (core.VERTEX, core.INDEX): ('Index', 'Vertex number, e.g. v12'),
    (core.VERTEX, core.POSITION): ('Position', 'Vertex position'),
    (core.VERTEX, core.NORMAL): ('Normal', 'Averaged vertex normal'),
    (core.EDGE, core.INDEX): ('Index', 'Edge number, e.g. e7'),
    (core.EDGE, core.POSITION): ('Midpoint', 'Position halfway along the edge'),
    (core.EDGE, core.LENGTH): ('Length', 'Distance between the end vertices'),
    (core.FACE, core.INDEX): ('Index', 'Face number, e.g. f3'),
    (core.FACE, core.POSITION): ('Center', 'Average position of the corners'),
    (core.FACE, core.NORMAL): ('Normal', 'Face normal'),
    (core.VERTEX_FACE, core.INDEX): ('Index', 'Vertex and face, e.g. vf12:3'),
    (core.VERTEX_FACE, core.NORMAL): (
        'Normal', 'Normal of the vertex as used by each face'),
}

DEPTH_OPTIONS = (
    (core.DEPTH_FADE, 'Fade',
     'Always readable. Distant and back-facing labels are dimmed.'),
    (core.DEPTH_OCCLUDE, 'Hide behind',
     'Labels behind any geometry are hidden by the viewport depth buffer.'),
    (core.DEPTH_XRAY, 'X-ray',
     'Every label is drawn on top at full strength.'),
)

STYLE = """
#PrecisionTool, #PrecisionTool QScrollArea, #body { background: #2b2d30; }
#PrecisionTool QWidget { color: #dfe1e5; font-size: 12px; }
#PrecisionTool QToolTip { color: #dfe1e5; background: #1e1f22;
    border: 1px solid #4e5157; }
#PrecisionTool #title { font-size: 16px; font-weight: bold; }
#PrecisionTool #card { background: #35373b; border-radius: 6px; }
#PrecisionTool #heading { font-weight: bold; }
#PrecisionTool #hint { color: #a9adb5; }
#PrecisionTool #status { color: #a9adb5; padding: 8px 14px; background: #232427; }
#PrecisionTool #status[level="error"] { color: #ff9b94; }
#PrecisionTool #status[level="warning"] { color: #f2c55c; }

#PrecisionTool QPushButton { background: #45484e; border: 1px solid #5a5e66;
    border-radius: 4px; padding: 5px 10px; min-height: 16px; }
#PrecisionTool QPushButton:hover { background: #50545b; }
#PrecisionTool QPushButton:pressed { background: #3a3d42; }
#PrecisionTool QPushButton:focus { border-color: #8ab4ff; }
#PrecisionTool QPushButton:checked { background: #2f65ca;
    border-color: #5b8def; color: white; font-weight: bold; }
#PrecisionTool QPushButton:checked:hover { background: #3a71d8; }
#PrecisionTool QPushButton:checked:focus { border-color: #ffffff; }
#PrecisionTool QPushButton:disabled { color: #7d818a; background: #3a3c40;
    border-color: #45484e; }
#PrecisionTool QPushButton[role="primary"] { background: #2f65ca;
    border-color: #5b8def; color: white; font-weight: bold; }
#PrecisionTool QPushButton[role="primary"]:hover { background: #3a71d8; }
#PrecisionTool QPushButton[role="primary"]:disabled { color: #7d818a;
    background: #3a3c40; border-color: #45484e; }
#PrecisionTool QPushButton[role="danger"] { color: #ff9b94;
    border-color: #a14a44; background: #47383a; }
#PrecisionTool QPushButton[role="danger"]:hover { background: #7a3530;
    color: white; }

#PrecisionTool QLineEdit, #PrecisionTool QSpinBox { background: #1e1f22;
    border: 1px solid #5a5e66; border-radius: 4px; padding: 4px 6px;
    selection-background-color: #2f65ca; }
#PrecisionTool QLineEdit:focus, #PrecisionTool QSpinBox:focus {
    border-color: #8ab4ff; }
#PrecisionTool QSlider::groove:horizontal { height: 4px; border-radius: 2px;
    background: #1e1f22; }
#PrecisionTool QSlider::sub-page:horizontal { background: #2f65ca;
    border-radius: 2px; }
#PrecisionTool QSlider::handle:horizontal { width: 14px; margin: -5px 0;
    border-radius: 7px; background: #dfe1e5; }
#PrecisionTool QSlider::handle:horizontal:focus { background: #8ab4ff; }
#PrecisionTool QScrollBar:vertical { background: #2b2d30; width: 10px; }
#PrecisionTool QScrollBar::handle:vertical { background: #5a5e66;
    border-radius: 4px; min-height: 30px; margin: 1px; }
#PrecisionTool QScrollBar::add-line, #PrecisionTool QScrollBar::sub-line {
    height: 0; }
#PrecisionTool QScrollBar::add-page, #PrecisionTool QScrollBar::sub-page {
    background: none; }
"""


def _label(text, name=None, wrap=False):
    label = QtWidgets.QLabel(text)
    if name:
        label.setObjectName(name)
    label.setWordWrap(wrap)
    return label


def _button(text, tip, role=None, checkable=False):
    button = QtWidgets.QPushButton(text)
    button.setToolTip(tip)
    button.setCheckable(checkable)
    button.setAutoDefault(False)
    if role:
        button.setProperty('role', role)
    return button


class Segmented(QtWidgets.QWidget):
    """A row of buttons where exactly one is on."""
    changed = QtCore.Signal(str)

    def __init__(self, options, current):
        super(Segmented, self).__init__()
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        group = QtWidgets.QButtonGroup(self)
        group.setExclusive(True)
        self.buttons = {}
        for value, title, tip in options:
            button = _button(title, tip, checkable=True)
            button.setChecked(value == current)
            button.clicked.connect(
                lambda _=False, v=value: self.changed.emit(v))
            group.addButton(button)
            layout.addWidget(button, 1)
            self.buttons[value] = button


class PrecisionToolWindow(QtWidgets.QDialog):

    def __init__(self, controller, parent=None):
        super(PrecisionToolWindow, self).__init__(parent)
        self.controller = controller
        self.settings = controller.settings
        self.setObjectName('PrecisionTool')
        self.setWindowTitle('Precision Tool')
        self.setWindowFlags(QtCore.Qt.Tool)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        self.setStyleSheet(STYLE)
        self._closed = False
        self._message = None

        body = QtWidgets.QWidget()
        body.setObjectName('body')
        column = QtWidgets.QVBoxLayout(body)
        column.setContentsMargins(12, 12, 12, 12)
        column.setSpacing(10)
        column.addLayout(self._build_header())
        column.addWidget(self._build_target())
        column.addWidget(self._build_labels())
        column.addWidget(self._build_depth())
        column.addWidget(self._build_text())
        column.addWidget(self._build_annotations())
        column.addStretch(1)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setWidget(body)

        self.status = _label('', 'status', wrap=True)
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(scroll, 1)
        outer.addWidget(self.status)
        self.setMinimumWidth(410)
        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        wanted = body.sizeHint().height() + self.status.sizeHint().height()
        self.resize(430, min(wanted + 30, int(screen.height() * 0.9)))

        controller.on_targets_changed = self._targets_changed
        # The viewport reports label counts as it redraws; just read them.
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.update_status)
        self._timer.start()
        self._targets_changed()

    # Construction -------------------------------------------------------
    def _card(self, title, *extras):
        card = QtWidgets.QFrame()
        card.setObjectName('card')
        layout = QtWidgets.QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(8)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(_label(title, 'heading'))
        row.addStretch(1)
        for extra in extras:
            row.addWidget(extra)
        layout.addLayout(row)
        return card, layout

    def _build_header(self):
        row = QtWidgets.QHBoxLayout()
        row.addWidget(_label('Precision Tool', 'title'))
        row.addStretch(1)
        self.enabled = _button(
            '', 'Show or hide all labels without losing your setup',
            checkable=True)
        self.enabled.setChecked(self.settings.enabled)
        self.enabled.toggled.connect(self._toggle_enabled)
        self._name_enabled()
        row.addWidget(self.enabled)
        return row

    def _build_target(self):
        self.pin = _button(
            'Pin', 'Keep labelling these objects when the selection changes',
            checkable=True)
        self.pin.toggled.connect(self._pin)
        card, layout = self._card('Object', self.pin)
        self.target = _label('', 'hint', wrap=True)
        layout.addWidget(self.target)
        self.scope = Segmented((
            (core.SCOPE_MESH, 'Whole mesh', 'Label every component'),
            (core.SCOPE_COMPONENTS, 'Selected components',
             'Label only the vertices, edges or faces you select'),
        ), self.settings.scope)
        self.scope.changed.connect(lambda v: self._set('scope', v))
        layout.addWidget(self.scope)
        return card

    def _build_labels(self):
        self.clear = _button('Clear', 'Turn every label type off')
        self.clear.clicked.connect(self._clear_fields)
        card, layout = self._card('Labels', self.clear)
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(6)
        self.field_buttons = {}
        columns = max(len(f) for f in core.FIELDS.values())
        for row, kind in enumerate(core.KINDS):
            # The swatch matches the label colour used in the viewport.
            swatch = QtWidgets.QLabel()
            swatch.setFixedSize(10, 10)
            swatch.setStyleSheet(
                'background: rgb({0}, {1}, {2}); border-radius: 5px;'.format(
                    *[int(c * 255) for c in core.COLORS[kind]]))
            grid.addWidget(swatch, row, 0)
            grid.addWidget(_label(KIND_TITLES[kind]), row, 1)
            for i, field in enumerate(core.FIELDS[kind]):
                key = (kind, field)
                title, tip = FIELD_TITLES[key]
                button = _button(title, tip, checkable=True)
                button.setAccessibleName(
                    '{0} {1}'.format(KIND_TITLES[kind], title))
                button.setChecked(key in self.settings.fields)
                button.toggled.connect(
                    lambda on, k=key: self._toggle_field(k, on))
                self.field_buttons[key] = button
                grid.addWidget(button, row, 2 + i)
        for i in range(columns):
            grid.setColumnStretch(2 + i, 1)
        layout.addLayout(grid)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(_label('Values in'))
        self.space = Segmented((
            (core.SPACE_WORLD, 'World space',
             'Values update as the object moves'),
            (core.SPACE_OBJECT, 'Object space',
             'Values relative to the object, ignoring its transform'),
        ), self.settings.space)
        self.space.changed.connect(lambda v: self._set('space', v))
        row.addWidget(self.space, 1)
        layout.addLayout(row)
        return card

    def _build_depth(self):
        card, layout = self._card('Viewport depth')
        self.depth = Segmented(DEPTH_OPTIONS, self.settings.depth_mode)
        self.depth.changed.connect(self._set_depth)
        layout.addWidget(self.depth)
        self.depth_hint = _label('', 'hint', wrap=True)
        layout.addWidget(self.depth_hint)
        self._describe_depth()
        return card

    def _build_text(self):
        card, layout = self._card('Text')
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(8)
        grid.setColumnStretch(1, 1)
        self.sliders = {}
        rows = (
            ('font_size', 'Size', ' px', 'Label text size'),
            ('precision', 'Decimals', '', 'Digits after the decimal point'),
            ('max_labels', 'Max labels', '',
             'Upper limit on labels per view. Lower is faster.'),
        )
        for row, (name, title, suffix, tip) in enumerate(rows):
            low, high = core.RANGES[name]
            value = getattr(self.settings, name)
            slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            spin = QtWidgets.QSpinBox()
            for widget in (slider, spin):
                widget.setRange(low, high)
                widget.setValue(value)
                widget.setToolTip(tip)
                widget.setAccessibleName(title)
            spin.setSuffix(suffix)
            spin.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
            spin.setFixedWidth(64)
            slider.valueChanged.connect(spin.setValue)
            spin.valueChanged.connect(slider.setValue)
            spin.valueChanged.connect(lambda v, n=name: self._set(n, v))
            grid.addWidget(_label(title), row, 0)
            grid.addWidget(slider, row, 1)
            grid.addWidget(spin, row, 2)
            self.sliders[name] = spin
        layout.addLayout(grid)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(6)
        for name, title, tip in (
                ('background', 'Dark backing',
                 'Draw a dark box behind each label for contrast'),
                ('declutter', 'Avoid overlaps',
                 'Skip labels that would cover a nearer one. '
                 'Zoom in to reveal more.')):
            button = _button(title, tip, checkable=True)
            button.setChecked(getattr(self.settings, name))
            button.toggled.connect(lambda on, n=name: self._set(n, on))
            row.addWidget(button, 1)
        layout.addLayout(row)
        return card

    def _build_annotations(self):
        card, layout = self._card('Save as annotations')
        layout.addWidget(_label(
            'Live labels are not saved with the scene. Bake them to create '
            'annotation nodes that are.', 'hint', wrap=True))
        row = QtWidgets.QHBoxLayout()
        row.addWidget(_label('Name'))
        self.name = QtWidgets.QLineEdit('annotation')
        self.name.setAccessibleName('Annotation name')
        self.name.setPlaceholderText('annotation')
        row.addWidget(self.name, 1)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(6)
        self.bake = _button(
            'Bake labels', 'Create annotation nodes for the current labels',
            role='primary')
        self.bake.clicked.connect(self._bake)
        self.rename = _button(
            'Rename selected', 'Give the selected annotations this name')
        self.rename.clicked.connect(self._rename)
        self.delete = _button(
            'Delete baked', 'Delete every annotation this tool has baked. '
            'You can undo this.', role='danger')
        self.delete.clicked.connect(self._delete)
        for button in (self.bake, self.rename, self.delete):
            row.addWidget(button, 1)
        layout.addLayout(row)
        return card

    # Changes ------------------------------------------------------------
    def _set(self, name, value):
        setattr(self.settings, name, value)
        self._changed()

    def _changed(self):
        self._message = None
        self.controller.settings_changed()
        self.update_status()

    def _name_enabled(self):
        self.enabled.setText(
            'Labels on' if self.enabled.isChecked() else 'Labels off')

    def _toggle_enabled(self, on):
        self._name_enabled()
        self._set('enabled', on)

    def _toggle_field(self, key, on):
        (self.settings.fields.add if on
         else self.settings.fields.discard)(key)
        self._changed()

    def _clear_fields(self):
        for button in self.field_buttons.values():
            button.blockSignals(True)
            button.setChecked(False)
            button.blockSignals(False)
        self.settings.fields.clear()
        self._changed()

    def _set_depth(self, value):
        self._set('depth_mode', value)
        self._describe_depth()

    def _describe_depth(self):
        for value, _, tip in DEPTH_OPTIONS:
            if value == self.settings.depth_mode:
                self.depth_hint.setText(tip)

    def _pin(self, on):
        self.pin.setText('Pinned' if on else 'Pin')
        self._message = None
        self.controller.set_pinned(on)

    def _targets_changed(self):
        names = self.controller.target_names()
        if self.pin.isChecked() != self.controller.pinned:
            self.pin.blockSignals(True)
            self.pin.setChecked(self.controller.pinned)
            self.pin.setText('Pinned' if self.controller.pinned else 'Pin')
            self.pin.blockSignals(False)
        if not names:
            text = 'Nothing to label yet'
        elif len(names) > 3:
            text = '{0} and {1} more'.format(
                ', '.join(names[:3]), len(names) - 3)
        else:
            text = ', '.join(names)
        self.target.setText(text)
        self.pin.setEnabled(bool(names) or self.controller.pinned)
        self.scope.setEnabled(not self.controller.pinned)
        self.update_status()

    # Annotations --------------------------------------------------------
    def _run(self, action, done, nothing):
        try:
            count = action()
        except Exception as exc:  # show it in the panel, not just the log
            self._message = ('error', 'Maya reported: {0}'.format(exc))
        else:
            self._message = (('info', done.format(count)) if count
                             else ('warning', nothing))
        self.update_status()

    def _bake(self):
        self._run(lambda: self.controller.bake(self.name.text()),
                  'Baked {0} annotation(s).',
                  'Nothing to bake. Select a mesh and a label type first.')

    def _rename(self):
        self._run(lambda: self.controller.rename_selected(self.name.text()),
                  'Renamed {0} annotation(s).',
                  'Select one or more annotations to rename.')

    def _delete(self):
        self._run(self.controller.delete_baked,
                  'Deleted {0} annotation group(s).',
                  'There are no baked annotations to delete.')

    # Status -------------------------------------------------------------
    def update_status(self):
        ready = bool(self.settings.fields and self.controller.target_names())
        self.bake.setEnabled(ready)
        self.clear.setEnabled(bool(self.settings.fields))
        level, text = self._message or self._live_status()
        self.status.setText(text)
        if self.status.property('level') != level:
            self.status.setProperty('level', level)
            self.status.style().unpolish(self.status)
            self.status.style().polish(self.status)

    def _live_status(self):
        stats = self.controller.stats()
        if not self.controller.target_names():
            if self.settings.scope == core.SCOPE_COMPONENTS:
                return 'info', ('Select vertices, edges or faces in the '
                                'viewport to label them.')
            return 'info', 'Select a polygon mesh in the viewport to begin.'
        if not self.settings.fields:
            return 'info', 'Choose what to show under Labels.'
        if not self.settings.enabled:
            return 'info', 'Labels are off.'
        if stats['error']:
            return 'error', 'Could not draw labels: ' + stats['error']
        if not stats['total'] and self.settings.scope == core.SCOPE_COMPONENTS:
            return 'info', ('The selected components do not match the label '
                            'types that are on.')
        text = 'Showing {shown} of {total} labels'.format(**stats)
        if stats['sampled']:
            return 'warning', text + (
                '. This mesh is dense, so only a sample is considered. Use '
                'Selected components for exact results.')
        if stats['shown'] < stats['total']:
            text += '. Zoom in or raise Max labels to see more.'
        return 'info', text

    # Closing ------------------------------------------------------------
    def shutdown(self):
        """Stop drawing and release callbacks; safe to call twice."""
        if not self._closed:
            self._closed = True
            self._timer.stop()
            self.controller.on_targets_changed = None
            self.controller.stop()

    def closeEvent(self, event):
        self.shutdown()
        super(PrecisionToolWindow, self).closeEvent(event)

    def reject(self):  # Escape bypasses closeEvent on QDialog
        self.close()
