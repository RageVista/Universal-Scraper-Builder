"""Field validation editor."""
from copy import deepcopy
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPlainTextEdit, QLineEdit, QListWidget, QPushButton, QDialogButtonBox, QMessageBox)
from universal_scraper_builder.core.transformations import VALIDATION_OPERATIONS, validate_field_rules, validate_extracted_values

class ValidationDialog(QDialog):
    def __init__(self, name, rules, parent=None):
        super().__init__(parent)
        self.rules = deepcopy(rules)
        self.setWindowTitle("Validation — " + name)
        self.resize(700, 650)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Invalid values are rejected and reported. Required checks run after fallback selectors."))
        self.items = QListWidget()
        layout.addWidget(self.items)
        self.op = QComboBox()
        self.op.addItems(VALIDATION_OPERATIONS.keys())
        layout.addWidget(self.op)
        self.a_label = QLabel()
        self.a = QPlainTextEdit()
        self.a.setMaximumHeight(90)
        self.b_label = QLabel()
        self.b = QLineEdit()
        for widget in (self.a_label,self.a,self.b_label,self.b):
            layout.addWidget(widget)
        bar = QHBoxLayout()
        for title, action in [("Add",lambda:self.change(False)),("Update",lambda:self.change(True)),("Remove",self.remove)]:
            button = QPushButton(title)
            button.clicked.connect(action)
            bar.addWidget(button)
        layout.addLayout(bar)
        layout.addWidget(QLabel("Sample final value"))
        self.sample = QLineEdit()
        layout.addWidget(self.sample)
        self.result = QLabel()
        self.result.setWordWrap(True)
        layout.addWidget(self.result)
        self.full = QLabel()
        self.full.setWordWrap(True)
        layout.addWidget(self.full)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.op.currentTextChanged.connect(self.update_labels)
        self.a.textChanged.connect(self.preview)
        self.b.textChanged.connect(self.preview)
        self.sample.textChanged.connect(self.preview)
        self.items.currentRowChanged.connect(self.select)
        self.update_labels()
        self.refresh()

    def update_labels(self, *_):
        labels = VALIDATION_OPERATIONS[self.op.currentText()]
        for i,(label,widget) in enumerate(((self.a_label,self.a),(self.b_label,self.b))):
            label.setVisible(i<len(labels))
            widget.setVisible(i<len(labels))
            label.setText(labels[i] if i<len(labels) else "")
        self.preview()

    def rule(self):
        labels = VALIDATION_OPERATIONS[self.op.currentText()]
        return {"op":self.op.currentText(),"a":self.a.toPlainText() if labels else "",
                "b":self.b.text() if len(labels)>1 else ""}

    def refresh(self):
        self.items.clear()
        for rule in self.rules:
            self.items.addItem(rule["op"] + " " + repr(rule.get("a","")) + " " + repr(rule.get("b","")))
        self.preview()

    def select(self,row):
        if 0<=row<len(self.rules):
            rule=self.rules[row]
            self.op.setCurrentText(rule["op"])
            self.a.setPlainText(rule.get("a",""))
            self.b.setText(rule.get("b",""))

    def change(self,update):
        rule=self.rule()
        try:
            validate_field_rules([rule])
        except ValueError as exc:
            QMessageBox.warning(self,"Invalid validation",str(exc))
            return
        row=self.items.currentRow()
        if update:
            if row<0:
                return
            self.rules[row]=rule
        else:
            self.rules.append(rule)
        self.refresh()

    def remove(self):
        row=self.items.currentRow()
        if row>=0:
            self.rules.pop(row)
            self.refresh()

    def preview(self,*_):
        values=[self.sample.text()] if self.sample.text().strip() else []
        for label,rules,prefix in ((self.result,[self.rule()],"Current rule"),(self.full,self.rules,"Saved rules")):
            try:
                accepted,errors=validate_extracted_values(values,rules)
                label.setText(prefix+": "+(" | ".join(errors) if errors else "Accepted" if accepted else "No value"))
            except ValueError as exc:
                label.setText(prefix+": "+str(exc))
