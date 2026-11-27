"""Per-field ordered CSS fallbacks and conditional value rules."""
from copy import deepcopy
import json
from bs4 import BeautifulSoup
import soupsieve
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QListWidget, QDialogButtonBox, QPlainTextEdit, QCheckBox,
    QTabWidget, QWidget, QFormLayout, QMessageBox)
from universal_scraper_builder.core.analyzer import extract_field
from universal_scraper_builder.core.transformations import CONDITION_OPERATORS, CONDITION_ACTIONS, apply_conditions

class FieldRulesDialog(QDialog):
    def __init__(self, name, rule, page, container, parent=None):
        super().__init__(parent)
        self.name, self.rule, self.page, self.container = name, rule, page, container
        self.fallbacks = deepcopy(rule.get("fallbacks", []))
        self.conditions = deepcopy(rule.get("conditions", []))
        self.setWindowTitle("Fallbacks / Conditions — " + name)
        self.resize(850, 760)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Primary selector: " + (rule["selector"] or "(empty)")))
        layout.addWidget(QLabel("Fallbacks share the primary attribute and value type. Conditions run after transformations, before URL resolution."))
        tabs = QTabWidget()
        layout.addWidget(tabs, 1)
        fallback_page = QWidget()
        fl = QVBoxLayout(fallback_page)
        self.flist = QListWidget()
        fl.addWidget(self.flist, 1)
        self.selector = QLineEdit()
        self.selector.setPlaceholderText("Alternative CSS selector")
        fl.addWidget(self.selector)
        self.flist.currentRowChanged.connect(self.select_fallback)
        self.add_buttons(fl, [("Add", lambda: self.change_fallback(False)), ("Update", lambda: self.change_fallback(True)),
                              ("Remove", lambda: self.remove(self.fallbacks, self.flist)),
                              ("Up", lambda: self.move(self.fallbacks, self.flist, -1)),
                              ("Down", lambda: self.move(self.fallbacks, self.flist, 1))])
        tabs.addTab(fallback_page, "Fallback selectors")
        condition_page = QWidget()
        cl = QVBoxLayout(condition_page)
        self.clist = QListWidget()
        cl.addWidget(self.clist, 1)
        form = QFormLayout()
        self.operator = QComboBox()
        self.operator.addItems(CONDITION_OPERATORS)
        self.match = QLineEdit()
        self.sensitive = QCheckBox()
        self.sensitive.setChecked(True)
        self.action = QComboBox()
        self.action.addItems(CONDITION_ACTIONS)
        self.replacement = QLineEdit()
        self.otherwise = QComboBox()
        self.otherwise.addItems(CONDITION_ACTIONS)
        self.else_replacement = QLineEdit()
        for label, widget in [("If value", self.operator), ("Compare with", self.match),
                              ("Case sensitive", self.sensitive), ("Then", self.action),
                              ("Then replacement", self.replacement), ("Otherwise", self.otherwise),
                              ("Otherwise replacement", self.else_replacement)]:
            form.addRow(label, widget)
        cl.addLayout(form)
        self.add_buttons(cl, [("Add", lambda: self.change_condition(False)), ("Update", lambda: self.change_condition(True)),
                              ("Remove", lambda: self.remove(self.conditions, self.clist)),
                              ("Up", lambda: self.move(self.conditions, self.clist, -1)),
                              ("Down", lambda: self.move(self.conditions, self.clist, 1))])
        self.clist.currentRowChanged.connect(self.select_condition)
        cl.addWidget(QLabel("Condition sample (already transformed, before URL resolution)"))
        self.sample = QLineEdit()
        cl.addWidget(self.sample)
        self.draft = QLineEdit()
        self.draft.setReadOnly(True)
        cl.addWidget(QLabel("Current condition preview (not yet added)"))
        cl.addWidget(self.draft)
        self.sequence = QLineEdit()
        self.sequence.setReadOnly(True)
        cl.addWidget(QLabel("Saved condition sequence result"))
        cl.addWidget(self.sequence)
        tabs.addTab(condition_page, "Conditions")
        layout.addWidget(QLabel("Loaded HTML preview — first 10 record containers, or entire single page"))
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMaximumHeight(160)
        layout.addWidget(self.preview)
        self.add_buttons(layout, [("Test Configured Rules", self.test_html)])
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        for widget in (self.operator, self.action, self.otherwise):
            widget.currentTextChanged.connect(self.preview_condition)
        for widget in (self.match, self.replacement, self.else_replacement, self.sample):
            widget.textChanged.connect(self.preview_condition)
        self.sensitive.toggled.connect(self.preview_condition)
        self.refresh()
        self.test_html()

    def add_buttons(self, layout, specs):
        row = QHBoxLayout()
        for label, callback in specs:
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        layout.addLayout(row)

    def refresh(self):
        self.flist.clear()
        self.flist.addItems(self.fallbacks)
        self.clist.clear()
        for rule in self.conditions:
            self.clist.addItem(f"{rule['operator']} {rule.get('match','')!r}: {rule['action']} / {rule.get('otherwise','keep')}")
        self.preview_condition()

    def select_fallback(self, row):
        if 0 <= row < len(self.fallbacks):
            self.selector.setText(self.fallbacks[row])

    def change_fallback(self, update):
        value = self.selector.text().strip()
        if not value:
            return
        try:
            soupsieve.compile(value)
        except Exception as exc:
            QMessageBox.warning(self, "Invalid selector", str(exc))
            return
        row = self.flist.currentRow()
        if update and row < 0:
            return
        if update:
            self.fallbacks[row] = value
        else:
            self.fallbacks.append(value)
            row = len(self.fallbacks)-1
        self.refresh()
        self.flist.setCurrentRow(row)
        self.test_html()

    def condition(self):
        return {"operator":self.operator.currentText(), "match":self.match.text(),
                "case_sensitive":self.sensitive.isChecked(), "action":self.action.currentText(),
                "replacement":self.replacement.text(), "otherwise":self.otherwise.currentText(),
                "else_replacement":self.else_replacement.text()}

    def select_condition(self, row):
        if 0 <= row < len(self.conditions):
            rule = self.conditions[row]
            self.operator.setCurrentText(rule["operator"])
            self.match.setText(rule.get("match",""))
            self.sensitive.setChecked(rule.get("case_sensitive",True))
            self.action.setCurrentText(rule["action"])
            self.replacement.setText(rule.get("replacement",""))
            self.otherwise.setCurrentText(rule.get("otherwise","keep"))
            self.else_replacement.setText(rule.get("else_replacement",""))
        self.preview_condition()

    def change_condition(self, update):
        row = self.clist.currentRow()
        if update and row < 0:
            return
        if update:
            self.conditions[row] = self.condition()
        else:
            self.conditions.append(self.condition())
            row = len(self.conditions)-1
        self.refresh()
        self.clist.setCurrentRow(row)
        self.test_html()

    def remove(self, values, widget):
        row = widget.currentRow()
        if 0 <= row < len(values):
            values.pop(row)
            self.refresh()
            self.test_html()

    def move(self, values, widget, delta):
        row = widget.currentRow()
        target = row + delta
        if row >= 0 and 0 <= target < len(values):
            values[row], values[target] = values[target], values[row]
            self.refresh()
            widget.setCurrentRow(target)
            self.test_html()

    def preview_condition(self, *_args):
        value = self.sample.text()
        self.draft.setText(apply_conditions(value, [self.condition()]) or "(rejected / empty)")
        self.sequence.setText(apply_conditions(value, self.conditions) or "(rejected / empty)")

    def test_html(self):
        if self.page is None:
            self.preview.setPlainText("Analyse URL first to test against loaded HTML.")
            return
        rule = {**self.rule, "fallbacks":self.fallbacks, "conditions":self.conditions}
        soup = BeautifulSoup(self.page.html, "html.parser")
        grouped = bool(self.container and self.name != "next_page")
        try:
            nodes = soup.select(self.container)[:10] if grouped else [soup]
            if not nodes:
                self.preview.setPlainText("No matching record containers.")
                return
            results = []
            for i, node in enumerate(nodes):
                values, selector, errors = extract_field(node, self.name, self.page.url, rule, grouped)
                results.append(f"Record {i+1}: {selector or '(no accepted value)'}")
                results.append(json.dumps(values, ensure_ascii=False))
                results.extend(errors)
            self.preview.setPlainText("\n".join(results))
        except Exception as exc:
            self.preview.setPlainText(str(exc))
