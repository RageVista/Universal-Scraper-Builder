"""UI-first, single-page named extraction draft."""
import json
from pathlib import Path
from threading import Event
from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QPlainTextEdit, QSplitter, QFileDialog, QMessageBox,
    QInputDialog, QCheckBox, QDialog, QFormLayout, QDialogButtonBox)
from ..core.fetch import fetch, validate_url
from ..core.following_process import validate_field, make_config, extract_named, generate_named_script
from .visual_inspector import VisualInspector

class CaptureInspector(VisualInspector):
    captured = Signal(str, str, str)

    def assign(self):
        if not self.inspect_button.isEnabled() or not self.selected_data:
            self.status.setText("Click an element on the loaded page first.")
            return
        self.captured.emit(self.selector.text(), self.attribute.currentText(), self.browser.url().toString())

    def assign_container(self):
        self.status.setText("Record grouping is not part of this single-page draft yet.")

class FollowingTestWorker(QObject):
    result = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.cancelled = Event()

    @Slot()
    def run(self):
        try:
            page = fetch(self.config["url"], self.config["mode"], cancel=self.cancelled)
            if not self.cancelled.is_set():
                data = extract_named(page.html, page.url, self.config["fields"])
                if not self.cancelled.is_set():
                    self.result.emit({"url": page.url, "data": data})
        except InterruptedError:
            pass
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()

class FollowingProcessTab(QWidget):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.fields = []
        self.bound_url = ""
        self.thread = None
        self.worker = None
        self.inspector = None
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.com/")
        self.mode = QComboBox()
        self.mode.addItem("Requests", "requests")
        self.mode.addItem("Selenium", "selenium")
        self.load_button = QPushButton("Load Website")
        self.load_button.clicked.connect(self.load)
        self.url.returnPressed.connect(self.load)
        for w in (QLabel("URL:"), self.url, QLabel("Script method:"), self.mode, self.load_button):
            bar.addWidget(w, 1 if w is self.url else 0)
        layout.addLayout(bar)
        note = QLabel("Load a visual preview, enable Inspect Elements, click an element, then Assign Selector to name it. Test Fields uses the selected Requests/Selenium method, not the embedded browser session.")
        note.setWordWrap(True)
        layout.addWidget(note)
        split = QSplitter()
        self.preview_host = QWidget()
        self.preview_layout = QVBoxLayout(self.preview_host)
        self.placeholder = QLabel("Enter a website URL and click Load Website.")
        self.preview_layout.addWidget(self.placeholder)
        split.addWidget(self.preview_host)
        panel = QWidget()
        right = QVBoxLayout(panel)
        right.addWidget(QLabel("Captured fields (single page)"))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Name", "CSS selector", "Attribute", "Type"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        right.addWidget(self.table)
        actions = QHBoxLayout()
        self.remove_button = QPushButton("Remove Field")
        self.remove_button.clicked.connect(self.remove)
        self.clear_button = QPushButton("Clear Fields")
        self.clear_button.clicked.connect(self.clear)
        actions.addWidget(self.remove_button)
        actions.addWidget(self.clear_button)
        right.addLayout(actions)
        self.test_button = QPushButton("Test Fields")
        self.test_button.clicked.connect(self.test)
        self.stop_button = QPushButton("Stop Test")
        self.stop_button.clicked.connect(self.stop)
        self.stop_button.setEnabled(False)
        self.code_button = QPushButton("Generate Python Script")
        self.code_button.clicked.connect(self.generate)
        self.export_button = QPushButton("Export Python Script")
        self.export_button.clicked.connect(self.export)
        for w in (self.test_button, self.stop_button, self.code_button, self.export_button):
            right.addWidget(w)
        self.status = QLabel("No fields captured.")
        self.status.setWordWrap(True)
        right.addWidget(self.status)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        right.addWidget(self.output, 1)
        split.addWidget(panel)
        split.setSizes([850, 450])
        layout.addWidget(split, 1)
        self.mode.currentIndexChanged.connect(self.invalidate)

    def invalidate(self, *_args):
        self.output.clear()

    def load(self):
        try:
            url = validate_url(self.url.text())
            from urllib.parse import urlsplit
            if urlsplit(url).username is not None or urlsplit(url).password is not None:
                raise ValueError("URLs containing credentials are not supported.")
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        if self.fields and QMessageBox.question(self, "Replace draft?", "Loading a new page clears captured fields. Continue?") != QMessageBox.Yes:
            return
        self.fields.clear()
        self.bound_url = ""
        self.refresh()
        if self.inspector is None:
            self.placeholder.hide()
            self.inspector = CaptureInspector(self.url.text, self)
            self.inspector.captured.connect(self.capture)
            self.preview_layout.addWidget(self.inspector)
        self.inspector.navigate(url)

    def capture(self, selector, attribute, url):
        if self.thread is not None:
            return
        if self.fields and url != self.bound_url:
            self.status.setText("Page changed. Clear fields before capturing from a different URL.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Name selected element")
        form = QFormLayout(dialog)
        name = QLineEdit()
        name.setPlaceholderText("product_name")
        attr = QLineEdit("text" if attribute == "auto" else attribute)
        absolute = QCheckBox("Resolve relative URLs")
        absolute.setChecked(attr.text() in ("href", "src", "data-src", "data-url"))
        form.addRow("Field name", name)
        form.addRow("CSS selector", QLabel(selector))
        form.addRow("Extract", attr)
        form.addRow(absolute)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            field = validate_field(name.text(), selector, attr.text(), absolute.isChecked())
            if any(f.name == field.name for f in self.fields):
                raise ValueError("This field name already exists.")
            make_config(url, self.mode.currentData(), self.fields + [field])
        except Exception as exc:
            self.status.setText(str(exc))
            return
        self.bound_url = url
        self.fields.append(field)
        self.refresh()

    def refresh(self):
        self.table.setRowCount(len(self.fields))
        for row, field in enumerate(self.fields):
            for col, value in enumerate((field.name, field.selector, field.attribute, "URL" if field.as_url else "Text")):
                self.table.setItem(row, col, QTableWidgetItem(value))
        self.invalidate()
        self.status.setText(f"{len(self.fields)} named fields. Draft URL: {self.bound_url or 'not captured'}")

    def remove(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.fields):
            del self.fields[row]
            if not self.fields:
                self.bound_url = ""
            self.refresh()

    def clear(self):
        if self.fields and QMessageBox.question(self, "Clear fields?", "Remove all captured fields?") == QMessageBox.Yes:
            self.fields.clear()
            self.bound_url = ""
            self.refresh()

    def config(self):
        return make_config(self.bound_url, self.mode.currentData(), self.fields)

    def script(self):
        return generate_named_script(self.bound_url, self.mode.currentData(), self.fields)

    def generate(self):
        try:
            self.output.setPlainText(self.script())
            self.status.setText("Standalone Python script generated. Review before export.")
        except Exception as exc:
            self.status.setText(str(exc))

    def export(self):
        try:
            script = self.script()
            path, _ = QFileDialog.getSaveFileName(self, "Export Python script", self.main.default_export_path("website_process.py"), "Python (*.py)")
            if path:
                Path(path).write_text(script, encoding="utf-8")
                self.status.setText("Script exported: " + path)
        except Exception as exc:
            self.status.setText(str(exc))

    def busy(self, active):
        for widget in (self.url, self.mode, self.load_button, self.remove_button, self.clear_button, self.test_button, self.code_button, self.export_button, self.preview_host):
            widget.setEnabled(not active)
        self.stop_button.setEnabled(active)

    def test(self):
        if self.thread is not None:
            return
        try:
            config = self.config()
        except Exception as exc:
            self.status.setText(str(exc))
            return
        self.output.clear()
        self.worker = FollowingTestWorker(config)
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.result.connect(self.show_result)
        self.worker.failed.connect(self.show_error)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.finished)
        self.thread.finished.connect(self.thread.deleteLater)
        self.busy(True)
        self.status.setText("Testing with " + config["mode"] + "...")
        self.thread.start()

    def show_result(self, result):
        self.output.setPlainText(json.dumps(result, ensure_ascii=False, indent=2))
        self.status.setText("Test complete. " + ", ".join(f"{k}: {len(v)} values" for k, v in result["data"].items()))

    def show_error(self, error):
        self.status.setText("Test failed: " + error)

    def stop(self):
        if self.worker is not None:
            self.worker.cancelled.set()
            self.status.setText("Stop requested; waiting for current operation.")

    def finished(self):
        self.thread = None
        self.worker = None
        self.busy(False)
