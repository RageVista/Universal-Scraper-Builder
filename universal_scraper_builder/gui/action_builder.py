"""Ordered browser action editor for the navigation test bench."""
from copy import deepcopy
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox,
    QLineEdit, QSpinBox, QPushButton, QLabel, QListWidget, QMessageBox)
from universal_scraper_builder.core.browser_actions import ACTIONS, prepare_actions

class ActionBuilder(QWidget):
    def __init__(self, start, parent=None):
        super().__init__(parent)
        self.start = start
        self.steps = []
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Configure ordered actions. Remember content or URL before an action that changes it."))
        self.items = QListWidget()
        layout.addWidget(self.items, 1)
        form = QFormLayout()
        self.op = QComboBox()
        self.op.addItems(list(ACTIONS))
        self.selector = QLineEdit()
        self.value = QLineEdit()
        self.timeout = QSpinBox()
        self.timeout.setRange(1,60)
        self.timeout.setValue(15)
        self.search = QLineEdit("Python")
        form.addRow("Action", self.op)
        form.addRow("CSS selector", self.selector)
        form.addRow("Value / delay seconds", self.value)
        form.addRow("Timeout seconds", self.timeout)
        form.addRow("Variable {search_term}", self.search)
        layout.addLayout(form)
        self.edit_bar = QHBoxLayout()
        for label, callback in [("Add Action", self.add), ("Update Selected", self.update_step),
                                ("Remove", self.remove), ("Move Up", lambda: self.move(-1)),
                                ("Move Down", lambda: self.move(1)), ("Load Search Example", self.example)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            self.edit_bar.addWidget(button)
        layout.addLayout(self.edit_bar)
        self.run_btn = QPushButton("Run Actions")
        self.run_btn.clicked.connect(self.run)
        layout.addWidget(self.run_btn)
        self.op.currentTextChanged.connect(self.update_controls)
        self.items.currentRowChanged.connect(self.select)
        self.update_controls()

    def update_controls(self, *_):
        op = self.op.currentText()
        selector, value = ACTIONS[op]
        self.selector.setEnabled(selector or op in ("remember_content", "wait_content_changed"))
        self.value.setEnabled(value)
        self.value.setPlaceholderText("{search_term}" if op == "enter_text" else "")

    def draft(self):
        return {"action":self.op.currentText(),
                "selector":self.selector.text().strip() if self.selector.isEnabled() else "",
                "value":self.value.text() if self.value.isEnabled() else "",
                "timeout":self.timeout.value()}

    def refresh(self, row=-1):
        self.items.clear()
        for i, step in enumerate(self.steps, 1):
            self.items.addItem(f"{i}. {step['action']} | {step['selector']} | {step['value']} | {step['timeout']}s")
        if 0 <= row < len(self.steps):
            self.items.setCurrentRow(row)

    def select(self, row):
        if 0 <= row < len(self.steps):
            step = self.steps[row]
            self.op.setCurrentText(step["action"])
            self.selector.setText(step["selector"])
            self.value.setText(step["value"])
            self.timeout.setValue(step["timeout"])

    def add(self):
        if len(self.steps) >= 100:
            return
        self.steps.append(self.draft())
        self.refresh(len(self.steps)-1)

    def update_step(self):
        row = self.items.currentRow()
        if row >= 0:
            self.steps[row] = self.draft()
            self.refresh(row)

    def remove(self):
        row = self.items.currentRow()
        if row >= 0:
            self.steps.pop(row)
            self.refresh(min(row,len(self.steps)-1))

    def move(self, delta):
        row = self.items.currentRow()
        target = row + delta
        if row >= 0 and 0 <= target < len(self.steps):
            self.steps[row], self.steps[target] = self.steps[target], self.steps[row]
            self.refresh(target)

    def example(self):
        if self.steps and QMessageBox.question(self,"Replace actions?","Replace the current sequence with the local search example?") != QMessageBox.Yes:
            return
        self.steps = [dict(action=op,selector=selector,value=value,timeout=5) for op,selector,value in [
            ("wait_visible","#search",""), ("clear_input","#search",""),
            ("enter_text","#search","{search_term}"), ("remember_content","#results",""),
            ("click","#submit",""), ("wait_content_changed","#results",""),
            ("wait_disappears","#loading",""), ("wait_text_contains","#results","{search_term}"),
            ("capture","","")]]
        self.refresh(0)

    def run(self):
        variables = {"search_term":self.search.text()}
        try:
            prepare_actions(self.steps, variables)
        except ValueError as exc:
            QMessageBox.warning(self,"Invalid actions",str(exc))
            return
        self.start(deepcopy(self.steps),variables)
