"""Visual editor for ordered per-value transformations."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QListWidget, QDialogButtonBox, QPlainTextEdit, QMessageBox)
from universal_scraper_builder.core.transformations import OPERATIONS, apply_transformations, validate_transformations, approve_custom_code, custom_is_approved

class TransformationDialog(QDialog):
    def __init__(self, name, steps, sample="", parent=None):
        super().__init__(parent)
        self.steps = steps
        self.setWindowTitle("Transformations — " + name)
        self.resize(800, 700)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Steps run top to bottom on each extracted value, before URL resolution."))
        self.items = QListWidget()
        layout.addWidget(self.items, 1)
        self.op = QComboBox()
        self.op.addItems(list(OPERATIONS))
        self.op.setMaxVisibleItems(24)
        layout.addWidget(self.op)
        self.a = QLineEdit()
        self.b = QLineEdit()
        self.a_label = QLabel()
        self.b_label = QLabel()
        layout.addWidget(self.a_label)
        layout.addWidget(self.a)
        layout.addWidget(self.b_label)
        layout.addWidget(self.b)
        self.code = QPlainTextEdit("def transform(value):\n    return value.strip()")
        self.code.setMaximumHeight(140)
        layout.addWidget(self.code)
        self.test_code = QPushButton("Review and Run Custom Python")
        self.test_code.clicked.connect(self.authorise_test)
        layout.addWidget(self.test_code)
        self.help_text = QLabel()
        self.help_text.setWordWrap(True)
        layout.addWidget(self.help_text)
        self.op.currentTextChanged.connect(self.operation_changed)
        bar = QHBoxLayout()
        for name, action in [("Add Step", self.add), ("Update Selected", self.update_step),
                             ("New Step", self.new_step), ("Remove", self.remove), ("Move Up", lambda: self.move(-1)),
                             ("Move Down", lambda: self.move(1))]:
            button = QPushButton(name)
            button.clicked.connect(action)
            bar.addWidget(button)
        layout.addLayout(bar)
        self.draft_label = QLabel("Current step preview (not yet saved)")
        layout.addWidget(self.draft_label)
        self.draft_input = QLineEdit()
        self.draft_input.setReadOnly(True)
        layout.addWidget(QLabel("Input to current step"))
        layout.addWidget(self.draft_input)
        self.draft_output = QLineEdit()
        self.draft_output.setReadOnly(True)
        layout.addWidget(QLabel("Output from current step"))
        layout.addWidget(self.draft_output)
        layout.addWidget(QLabel("Sample extracted value (editable)"))
        self.sample = QLineEdit(sample)
        layout.addWidget(self.sample)
        layout.addWidget(QLabel("Full configured sequence result (saved steps only)"))
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(100)
        layout.addWidget(self.output)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.sample.textChanged.connect(self.preview)
        self.op.currentTextChanged.connect(self.preview_draft)
        self.a.textChanged.connect(self.preview_draft)
        self.b.textChanged.connect(self.preview_draft)
        self.code.textChanged.connect(self.preview_draft)
        self.items.currentRowChanged.connect(self.selected)
        self.operation_changed(self.op.currentText())
        self.refresh()

    def operation_changed(self, op):
        labels = OPERATIONS[op]
        for i, widget in enumerate((self.a, self.b)):
            label = (self.a_label, self.b_label)[i]
            label.setVisible(i < len(labels))
            label.setText(labels[i] if i < len(labels) else "")
            widget.setVisible(i < len(labels))
            widget.setPlaceholderText(labels[i] if i < len(labels) else "")
        self.code.setVisible(op == "custom_python")
        self.test_code.setVisible(True)
        hints = {
            "custom_python": "Trusted code only. Runs with your account permissions in a separate process, not a security sandbox. Explicit review required.",
            "regex_extract": "Example: \\d+ with group 0 extracts 22 from In stock (22 available). No match returns no value.",
            "regex_replace": "Example: \\s+ with replacement _ replaces whitespace. Python regex syntax; use inline (?i) for case-insensitive matching.",
            "url_filename": "Returns the last path segment without query or fragment. Use field Value type = text for filenames.",
            "url_domain": "Returns the hostname without port. Relative URLs have no hostname until resolved.",
            "url_query_param": "Returns the first decoded value of the named query parameter.",
            "url_encode": "Encodes a single URL component, including slash and colon; not an entire URL.",
            "url_replace_component": "Replace scheme, netloc (host and optional port), path, query or fragment. Empty replacement removes that component.",
        }
        self.help_text.setText(hints.get(op, "URL operations run before final URL resolution. Use Value type = text when extracting URL components." if op.startswith("url_") else ""))
        self.help_text.setVisible(bool(self.help_text.text()))

    def step(self):
        op = self.op.currentText()
        labels = OPERATIONS[op]
        if op == "custom_python":
            return {"op": op, "code": self.code.toPlainText()}
        return {"op":op, **({"a":self.a.text()} if labels else {}),
                **({"b":self.b.text()} if len(labels)>1 else {})}

    def refresh(self, row=-1):
        self.items.clear()
        for step in self.steps:
            op = step["op"]
            label = op.replace("_", " ").capitalize()
            if op == "custom_python":
                label += " | transform(value)"
            else:
                label += "".join(f" | {name}: {step.get(key, '')!r}" for name, key in zip(OPERATIONS[op], ("a", "b")))
            self.items.addItem(label)
        self.items.setCurrentRow(row)
        self.preview()

    def selected(self, row):
        if 0 <= row < len(self.steps):
            step = self.steps[row]
            self.op.setCurrentText(step["op"])
            self.a.setText(step.get("a",""))
            self.b.setText(step.get("b",""))
            if step["op"] == "custom_python":
                self.code.setPlainText(step.get("code",""))
        self.preview_draft()

    def new_step(self):
        self.items.setCurrentRow(-1)
        self.items.clearSelection()
        self.preview_draft()

    def add(self):
        try:
            validate_transformations([self.step()])
        except ValueError as exc:
            self.draft_output.setText("Step error: " + str(exc))
            return
        self.steps.append(self.step())
        self.refresh()

    def update_step(self):
        row = self.items.currentRow()
        if row >= 0:
            try:
                validate_transformations([self.step()])
            except ValueError as exc:
                self.draft_output.setText("Step error: " + str(exc))
                return
            self.steps[row] = self.step()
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

    def authorise_test(self):
        row = self.items.currentRow()
        draft = self.step()
        proposed = self.steps[:row] + [draft] + self.steps[row+1:] if 0 <= row < len(self.steps) else self.steps + [draft]
        codes = list(dict.fromkeys(s["code"] for s in [*self.steps, *proposed] if s["op"] == "custom_python"))
        if codes and QMessageBox.warning(self, "Run trusted Python?", "This code runs with your account permissions. Review every function before executing.\n\n" + "\n\n".join(codes), QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            for code in codes:
                approve_custom_code(code)
            self.preview_draft(explicit=True)
            self.output.setPlainText(apply_transformations(self.sample.text(), self.steps))
        except (ValueError, TypeError) as exc:
            self.output.setPlainText("Sequence error: " + str(exc))

    def preview_draft(self, *_args, explicit=False):
        row = self.items.currentRow()
        editing = 0 <= row < len(self.steps)
        prefix = self.steps[:row] if editing else self.steps
        self.draft_label.setText(f"Current step preview — replacing step {row+1}" if editing else "Current step preview — appending a new step")
        if not explicit:
            if any(s["op"] == "custom_python" for s in self.steps):
                self.output.setPlainText("Run explicit test to refresh saved sequence.")
            if any(s["op"] == "custom_python" for s in prefix):
                self.draft_input.setText("Earlier Python step requires explicit test")
                self.draft_output.setText("Awaiting Python execution")
                return
        try:
            value = apply_transformations(self.sample.text(), prefix)
            self.draft_input.setText(value)
            if not explicit and self.step()["op"] == "custom_python":
                self.draft_output.setText("Awaiting Python execution")
                return
            self.draft_output.setText(apply_transformations(value, [self.step()]))
        except (ValueError, TypeError) as exc:
            self.draft_output.setText("Step error: " + str(exc))

    def preview(self, *_args):
        self.preview_draft()
        try:
            validate_transformations(self.steps)
        except ValueError as exc:
            self.output.setPlainText("Invalid step: " + str(exc))
            self.buttons.button(QDialogButtonBox.Ok).setEnabled(False)
            return
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(True)
        if any(s["op"] == "custom_python" for s in self.steps):
            self.output.setPlainText("Custom Python sequence is not executed automatically. Test explicitly or run the workflow.")
            return
        try:
            self.output.setPlainText(apply_transformations(self.sample.text(), self.steps))
        except ValueError as exc:
            self.output.setPlainText("Sample error: " + str(exc))
