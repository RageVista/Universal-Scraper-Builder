"""Workflow configuration UI. Execution is deliberately deferred to the next increment."""
from copy import deepcopy
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QDialog,
    QFormLayout, QLineEdit, QComboBox, QSpinBox, QCheckBox, QDialogButtonBox,
    QMessageBox, QPlainTextEdit)
from universal_scraper_builder.core.workflow import snapshot, validate_stages
from universal_scraper_builder.core.models import SiteConfig, resolve_preset
from universal_scraper_builder.core.fetch import validate_url

class WorkflowBuilder(QWidget):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.stages = []
        self.editing_id = None
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Build ordered stages using the existing Selector Builder. Each stage keeps its own rules."))
        bar = QHBoxLayout()
        for name, action in [("Add Current as Stage", self.add_current), ("Configure Stage", self.configure),
                             ("Edit Rules in Builder", self.edit_rules), ("Update Stage Rules", self.update_rules),
                             ("Remove", self.remove), ("Move Up", lambda: self.move(-1)),
                             ("Move Down", lambda: self.move(1))]:
            button = QPushButton(name)
            button.clicked.connect(action)
            bar.addWidget(button)
        layout.addLayout(bar)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Stage", "Name", "URL source", "Method", "Pages", "Fields", "Enabled"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self.details)
        layout.addWidget(self.table, 2)
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        layout.addWidget(self.info, 1)
        self.status = QLabel("Stages are held in memory in this initial build. Save/load and execution are not yet implemented.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        check = QPushButton("Validate Workflow")
        check.clicked.connect(self.validate)
        layout.addWidget(check)

    def selected(self):
        row = self.table.currentRow()
        return self.stages[row] if 0 <= row < len(self.stages) else None

    def refresh(self, selected=None):
        self.table.setRowCount(len(self.stages))
        names = {s.id: s.name for s in self.stages}
        for i, s in enumerate(self.stages):
            source = (names.get(s.source_stage, "Missing stage") + " → " + s.source_field
                      if s.source_stage else s.config.start_url)
            for j, value in enumerate([i+1, s.name, source, s.config.fetch_mode, s.config.max_pages,
                                        len(s.config.selectors), "Yes" if s.enabled else "No"]):
                self.table.setItem(i, j, QTableWidgetItem(str(value)))
            if s.id == selected:
                self.table.selectRow(i)
        self.details()

    def details(self):
        import json
        s = self.selected()
        self.info.setPlainText(json.dumps({"sample_url": s.config.start_url, "record_container": s.config.record_container,
            "max_inputs": s.max_inputs, "rules": s.config.selectors}, indent=2, ensure_ascii=False) if s else "")

    def add_current(self):
        try:
            config = self.main.current_config()
            s = snapshot(config, f"Stage {len(self.stages)+1}")
            if self.stages:
                s.source_stage = self.stages[-1].id
            self.stages.append(s)
            self.refresh(s.id)
            self.configure()
        except Exception as exc:
            QMessageBox.warning(self, "Workflow", str(exc))

    def configure(self):
        s = self.selected()
        if not s:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Configure workflow stage")
        dialog.setMinimumWidth(760)
        dialog.resize(900, dialog.sizeHint().height())
        form = QFormLayout(dialog)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        name = QLineEdit(s.name)
        url = QLineEdit(s.config.start_url)
        url.setMinimumWidth(540)
        url.setCursorPosition(0)
        url.setToolTip(s.config.start_url)
        url.textChanged.connect(url.setToolTip)
        source = QComboBox()
        source.addItem("Starting URL", "")
        for parent in self.stages[:self.stages.index(s)]:
            source.addItem(parent.name, parent.id)
        source.setCurrentIndex(max(0, source.findData(s.source_stage)))
        field = QComboBox()
        def fields():
            field.clear()
            parent = next((p for p in self.stages if p.id == source.currentData()), None)
            if parent:
                field.addItems([key for key in parent.config.selectors if key != "next_page"])
        source.currentIndexChanged.connect(fields)
        fields()
        field.setCurrentText(s.source_field)
        method = QComboBox()
        method.addItems(["requests", "selenium"])
        method.setCurrentText(s.config.fetch_mode)
        pages = QSpinBox()
        pages.setRange(1, 100)
        pages.setValue(s.config.max_pages)
        inputs = QSpinBox()
        inputs.setRange(1, 1000)
        inputs.setValue(s.max_inputs)
        enabled = QCheckBox()
        enabled.setChecked(s.enabled)
        for label, widget in [("Name", name), ("Sample / starting URL", url), ("URL source", source),
                              ("Source field", field), ("Fetch method", method), ("Pages per input", pages),
                              ("Max input URLs", inputs), ("Enabled", enabled)]:
            form.addRow(label, widget)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            checked_url = validate_url(url.text())
            if not name.text().strip():
                raise ValueError("Stage name is required.")
        except ValueError as exc:
            QMessageBox.warning(self, "Workflow", str(exc))
            return
        s.name = name.text().strip()
        s.config.start_url = checked_url
        s.config.fetch_mode = method.currentText()
        s.config.max_pages = pages.value()
        s.source_stage = source.currentData()
        s.source_field = field.currentText() if s.source_stage else ""
        s.enabled = enabled.isChecked()
        s.max_inputs = inputs.value()
        self.refresh(s.id)

    def edit_rules(self):
        s = self.selected()
        if not s:
            return
        if self.main.thread is not None:
            QMessageBox.warning(self, "Workflow", "Stop the active analysis first.")
            return
        if QMessageBox.question(self, "Edit stage", "Replace the current editor rules with this stage snapshot?") != QMessageBox.Yes:
            return
        c = deepcopy(s.config)
        self.main.url.setText(c.start_url)
        self.main.mode.setCurrentText(c.fetch_mode)
        self.main.pages.setValue(c.max_pages)
        self.main.active_preset = resolve_preset(c.preset, c.selectors)
        self.main.preset.setCurrentText(self.main.active_preset)
        self.main.set_rules(c.selectors)
        self.main.container.setText(c.record_container)
        self.main.current_page = None
        self.main.dom.clear()
        self.main.html_source.clear()
        self.main.suggestion_table.setRowCount(0)
        self.editing_id = s.id
        self.status.setText("Editing " + s.name + ". Analyse its sample URL, then return here and click Update Stage Rules.")
        self.main.tabs.setCurrentIndex(1)

    def update_rules(self):
        s = self.selected()
        if not s or s.id != self.editing_id:
            QMessageBox.warning(self, "Workflow", "Choose Edit Rules in Builder for this stage first.")
            return
        try:
            s.config = deepcopy(self.main.current_config())
            self.editing_id = None
            self.refresh(s.id)
            self.status.setText("Updated " + s.name)
        except Exception as exc:
            QMessageBox.warning(self, "Workflow", str(exc))

    def remove(self):
        s = self.selected()
        if s and QMessageBox.question(self, "Remove stage", "Remove " + s.name + "?") == QMessageBox.Yes:
            self.stages.remove(s)
            if self.editing_id == s.id:
                self.editing_id = None
            self.refresh()

    def move(self, delta):
        s = self.selected()
        if s:
            i = self.stages.index(s)
            j = i + delta
            if 0 <= j < len(self.stages):
                self.stages[i], self.stages[j] = self.stages[j], self.stages[i]
                self.refresh(s.id)

    def validate(self):
        errors = validate_stages(self.stages)
        self.status.setText("\n".join(errors) if errors else "Workflow configuration valid. Execution will be added in the next build.")
