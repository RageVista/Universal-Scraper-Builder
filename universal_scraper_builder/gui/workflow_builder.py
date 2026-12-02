"""Workflow configuration UI. Execution is deliberately deferred to the next increment."""
from copy import deepcopy
from PySide6.QtCore import Qt, QObject, QThread, Signal, Slot, QTimer
from time import monotonic
from ..core.history import summarize
from threading import Event
import json
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QDialog,
    QFormLayout, QLineEdit, QComboBox, QSpinBox, QCheckBox, QDialogButtonBox,
    QMessageBox, QPlainTextEdit, QFileDialog, QProgressBar, QDoubleSpinBox)
from universal_scraper_builder.core.workflow import snapshot, validate_stages, run_workflow, url_fields
from universal_scraper_builder.core.models import SiteConfig, resolve_preset
from universal_scraper_builder.core.demo_workflow import configured_url_field_names
from universal_scraper_builder.core.fetch import validate_url
from universal_scraper_builder.core.workflow_export import generate_workflow_script, export_workflow

from .stage_navigation_dialog import StageNavigationDialog
from .verification_dialog import VerificationWorker, VerificationDialog
from universal_scraper_builder.core.workflow_verification import bounded_stages

class WorkflowWorker(QObject):
    progress = Signal(str)
    monitor = Signal(object)
    result = Signal(object)
    failed = Signal(str)
    finished = Signal()
    waiting = Signal(bool)

    def __init__(self, stages):
        super().__init__()
        self.stages = deepcopy(stages)
        self.cancel = Event()
        self.resume = Event()

    @Slot()
    def run(self):
        try:
            self.result.emit(run_workflow(self.stages, self.cancel, self.progress.emit, monitor=self.monitor.emit, resume=self.resume, waiting=self.waiting.emit))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()


class WorkflowBuilder(QWidget):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.stages = []
        self.saved_snapshot = None
        self.editing_id = None
        self.thread = None
        self.worker = None
        self.report = None
        self.report_stage_snapshot = None
        self.edit_buttons = []
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Build ordered stages using the existing Selector Builder. Each stage keeps its own rules."))
        saved = QHBoxLayout()
        self.workflow_name = QLineEdit("Books Workflow")
        self.saved = QComboBox()
        saved.addWidget(QLabel("Workflow:"))
        saved.addWidget(self.workflow_name, 1)
        saved.addWidget(self.saved, 1)
        for label, action in [("New Workflow", self.new_workflow), ("Clear All Stages", self.clear_stages), ("Save Workflow", self.save_workflow), ("Load Workflow", self.load_workflow)]:
            button = QPushButton(label)
            button.clicked.connect(action)
            saved.addWidget(button)
            self.edit_buttons.append(button)
        layout.addLayout(saved)
        templates = QPushButton('Workflow Templates')
        templates.clicked.connect(self.open_templates)
        self.edit_buttons.append(templates)
        layout.addWidget(templates)
        self.refresh_saved()
        bar = QHBoxLayout()
        for name, action in [("Add Current as Stage", self.add_current), ("Add Blank Stage", self.add_blank), ("Duplicate Stage", self.duplicate), ("Configure Stage", self.configure), ("Navigation", self.configure_navigation),
                             ("Edit Rules in Builder", self.edit_rules), ("Update Stage Rules", self.update_rules),
                             ("Remove", self.remove), ("Move Up", lambda: self.move(-1)),
                             ("Move Down", lambda: self.move(1))]:
            button = QPushButton(name)
            button.clicked.connect(action)
            bar.addWidget(button)
            if name != "Update Stage Rules":
                self.edit_buttons.append(button)
            else:
                self.update_button = button
                button.setEnabled(False)
        layout.addLayout(bar)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["Stage", "Name", "URL source", "Method", "Pages", "Fields", "Workers", "Enabled"])
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self.details)
        layout.addWidget(self.table, 2)
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        layout.addWidget(self.info, 1)
        self.status = QLabel("Save your workflow before closing the application.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        check = QPushButton("Validate Workflow")
        check.clicked.connect(self.validate)
        layout.addWidget(check)
        controls = QHBoxLayout()
        self.run_button = QPushButton("Run Full Workflow")
        self.run_button.clicked.connect(self.run)
        self.stop_button = QPushButton("Stop Workflow")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop)
        export = QPushButton("Export Workflow Results JSON")
        export.clicked.connect(self.export_report)
        self.resume_button = QPushButton('Resume sign-in')
        self.resume_button.setEnabled(False)
        self.resume_button.clicked.connect(self.resume_session)
        for button in (self.run_button, self.stop_button, self.resume_button, export):
            controls.addWidget(button)
        code = QPushButton("Python Code Preview / Export")
        code.clicked.connect(self.preview_code)
        controls.addWidget(code)
        self.edit_buttons.append(code)
        layout.addLayout(controls)
        verify=QPushButton('Verify Fields / Test Standalone Scraper')
        verify.clicked.connect(self.verify_scraper)
        self.edit_buttons.append(verify)
        layout.addWidget(verify)
        self.progress_label = QLabel("No workflow running")
        layout.addWidget(self.progress_label)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)
        self.worker_table = QTableWidget(0, 4)
        self.worker_table.setHorizontalHeaderLabels(["Worker", "Status", "Input", "URL"])
        self.worker_table.verticalHeader().hide()
        self.worker_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.worker_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.worker_table.setMaximumHeight(190)
        layout.addWidget(self.worker_table)
        self.elapsed = QLabel("Elapsed: 0.0 s")
        layout.addWidget(self.elapsed)
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.update_elapsed)
        self.started_at = None
        self.activity = QPlainTextEdit()
        self.activity.setReadOnly(True)
        self.activity.setMaximumBlockCount(2000)
        layout.addWidget(self.activity, 1)

    def open_templates(self):
        if self.thread is not None or self.editing_id is not None:
            return
        from .templates_dialog import TemplatesDialog
        TemplatesDialog(self).exec()

    def sync_controls(self):
        editing = self.editing_id is not None
        running = self.thread is not None
        for button in self.edit_buttons:
            button.setEnabled(not editing and not running)
        self.update_button.setEnabled(editing and not running)
        self.run_button.setEnabled(not editing and not running)
        self.table.setEnabled(not editing and not running)

    def add_blank(self):
        try:
            config = self.main.current_config()
            config.selectors = {}
            config.record_container = ""
            config.preset = "Custom Website"
            config.max_pages = self.main.preferences.max_pages
            config.fetch_mode = self.main.preferences.fetch_mode
            s = snapshot(config, f"Stage {len(self.stages)+1}")
            s.workers = self.main.preferences.workers
            s.request_delay = self.main.preferences.request_delay
            if self.stages:
                s.source_stage = self.stages[-1].id
            self.stages.append(s)
            self.refresh(s.id)
            self.configure()
        except Exception as exc:
            QMessageBox.warning(self, "Workflow", str(exc))

    def duplicate(self):
        s = self.selected()
        if not s:
            return
        copy = snapshot(s.config, s.name + " copy")
        copy.source_stage = s.source_stage
        copy.source_field = s.source_field
        copy.max_inputs = s.max_inputs
        copy.workers = s.workers
        copy.request_delay = s.request_delay
        copy.enabled = s.enabled
        copy.navigation = deepcopy(s.navigation)
        self.stages.insert(self.stages.index(s)+1, copy)
        self.refresh(copy.id)
        self.status.setText("Stage duplicated. Configure its source and rules before running.")

    def selected(self):
        row = self.table.currentRow()
        return self.stages[row] if 0 <= row < len(self.stages) else None

    def refresh(self, selected=None):
        self.table.setRowCount(len(self.stages))
        names = {s.id: s.name for s in self.stages}
        for i, s in enumerate(self.stages):
            source = (names.get(s.source_stage, "Missing stage") + " → " + s.source_field
                      if s.source_stage else s.config.start_url)
            for j, value in enumerate([i+1, s.name, source, s.config.fetch_mode + ("/" + s.navigation.get("mode","url") if s.navigation.get("mode","url") != "url" else ""), s.config.max_pages,
                                        len(s.config.selectors), s.workers, "Yes" if s.enabled else "No"]):
                self.table.setItem(i, j, QTableWidgetItem(str(value)))
            if s.id == selected:
                self.table.selectRow(i)
        self.details()

    def details(self):
        import json
        s = self.selected()
        self.info.setPlainText(json.dumps({"sample_url": s.config.start_url, "record_container": s.config.record_container,
            "max_inputs": s.max_inputs, "workers": s.workers, "request_delay": s.request_delay, "navigation":s.navigation, "rules": s.config.selectors}, indent=2, ensure_ascii=False) if s else "")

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

    def configure_navigation(self):
        s = self.selected()
        if s is None:
            return
        dialog = StageNavigationDialog(s,self.main,self)
        if dialog.exec() == QDialog.Accepted:
            s.navigation,s.config.fetch_mode = dialog.result_config
            self.refresh(s.id)

    def resume_session(self):
        if self.worker is not None:
            self.resume_button.setEnabled(False)
            self.worker.resume.set()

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
                field.addItems(configured_url_field_names(parent.config.selectors))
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
        workers = QSpinBox()
        workers.setRange(1, 10)
        workers.setValue(s.workers)
        delay = QDoubleSpinBox()
        delay.setRange(0, 60)
        delay.setSingleStep(0.25)
        delay.setSuffix(" s")
        delay.setValue(s.request_delay)
        enabled = QCheckBox()
        enabled.setChecked(s.enabled)
        for label, widget in [("Name", name), ("Sample / starting URL", url), ("URL source", source),
                              ("Source field", field), ("Fetch method", method), ("Pages per input", pages),
                              ("Max input URLs", inputs), ("Parallel workers", workers), ("Request start delay", delay), ("Enabled", enabled)]:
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
        s.workers = workers.value()
        s.request_delay = delay.value()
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
        self.main.set_record_container(c.record_container)
        self.main.current_page = None
        self.main.dom.clear()
        self.main.html_source.clear()
        self.main.suggestion_table.setRowCount(0)
        self.editing_id = s.id
        self.main.set_stage_editing(s.name)
        self.sync_controls()
        self.status.setText("Editing " + s.name + ". Analyse its sample URL, then return here and click Update Stage Rules.")
        self.main.tabs.setCurrentIndex(1)

    def update_rules(self):
        s = next((stage for stage in self.stages if stage.id == self.editing_id), None)
        if not s:
            QMessageBox.warning(self, "Workflow", "Choose Edit Rules in Builder for this stage first.")
            return
        try:
            s.config = deepcopy(self.main.current_config())
            self.editing_id = None
            self.main.set_stage_editing()
            self.sync_controls()
            self.refresh(s.id)
            self.status.setText("Updated " + s.name)
            self.main.tabs.setCurrentWidget(self)
        except Exception as exc:
            QMessageBox.warning(self, "Workflow", str(exc))

    def cancel_edit(self):
        if self.editing_id is None:
            return
        if QMessageBox.question(self, "Cancel stage editing", "Discard unsaved changes to this stage?") != QMessageBox.Yes:
            return
        s = next((stage for stage in self.stages if stage.id == self.editing_id), None)
        if s:
            c = s.config
            self.main.url.setText(c.start_url)
            self.main.mode.setCurrentText(c.fetch_mode)
            self.main.pages.setValue(c.max_pages)
            self.main.active_preset = resolve_preset(c.preset, c.selectors)
            self.main.preset.setCurrentText(self.main.active_preset)
            self.main.set_rules(c.selectors)
            self.main.set_record_container(c.record_container)
            self.main.current_page = None
            self.main.dom.clear()
            self.main.html_source.clear()
            self.main.suggestion_table.setRowCount(0)
        self.editing_id = None
        self.main.set_stage_editing()
        self.sync_controls()
        self.status.setText("Stage editing cancelled.")
        self.main.tabs.setCurrentWidget(self)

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
        self.status.setText("\n".join(errors) if errors else "Workflow configuration valid. Ready to run.")
        from PySide6.QtGui import QColor
        for i,s in enumerate(self.stages):
            messages=[e for e in errors if e.startswith((s.name.strip() or "(unnamed)") + ":")]
            for j in range(self.table.columnCount()):
                item=self.table.item(i,j)
                item.setBackground(QColor("#ffe4e6") if messages else QColor(Qt.transparent))
                item.setToolTip("\n".join(messages) if messages else item.text())

    def confirm_replace(self, title):
        if self.thread is not None or self.editing_id is not None:
            return False
        dirty = bool(self.stages) and self.saved_snapshot != (self.workflow_name.text().strip(), self.stages)
        message = "Discard unsaved workflow changes?" if dirty else "Clear or replace the current editor stages? Saved workflows are not deleted."
        return not self.stages or QMessageBox.question(self,title,message,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes

    def clear_stages(self):
        if not self.confirm_replace("Clear all stages"):
            return
        self.stages.clear()
        self.saved_snapshot = None
        self.report = None
        self.report_stage_snapshot = None
        self.main.workflow_results.clear()
        self.worker_table.setRowCount(0)
        self.progress_bar.setRange(0,1)
        self.progress_bar.setValue(0)
        self.progress_label.setText("No workflow running")
        self.elapsed.setText("Elapsed: 0.0 s")
        self.activity.clear()
        self.refresh()
        self.status.setText("Editor cleared. Saved workflows are unchanged.")
        return True

    def new_workflow(self):
        if self.clear_stages():
            self.workflow_name.setText("")
            self.workflow_name.setFocus()
            self.status.setText("New workflow: enter a name and add the first stage.")

    def refresh_saved(self):
        self.saved.clear()
        self.saved.addItems(self.main.store.list_workflows())

    def save_workflow(self):
        if self.editing_id:
            QMessageBox.warning(self, "Workflow", "Update Stage Rules before saving.")
            return
        try:
            name = self.workflow_name.text().strip()
            self.main.store.save_workflow(name, self.stages)
            self.refresh_saved()
            self.saved.setCurrentText(name)
            self.saved_snapshot = (name, deepcopy(self.stages))
            self.status.setText("Saved workflow: " + name)
            self.record_history(name,"Saved")
        except Exception as exc:
            QMessageBox.warning(self, "Workflow", str(exc))

    def load_workflow(self):
        if self.thread is not None or not self.saved.currentText():
            return
        if not self.confirm_replace("Load workflow"):
            return
        if self.editing_id:
            return
            return
        try:
            self.stages = self.main.store.load_workflow(self.saved.currentText())
            self.workflow_name.setText(self.saved.currentText())
            self.saved_snapshot = (self.workflow_name.text().strip(), deepcopy(self.stages))
            self.editing_id = None
            self.refresh()
            self.status.setText("Workflow loaded.")
            self.record_history(self.workflow_name.text().strip(),"Opened")
        except Exception as exc:
            QMessageBox.warning(self, "Workflow", str(exc))

    def record_history(self,name,status,records=None,errors=None,duration=None):
        if not name or name not in self.main.store.list_workflows():
            return
        url=self.stages[0].config.start_url if self.stages else ""
        self.main.history.record("Workflow",name,name,url,status,records,errors,duration)

    @Slot(str)
    def run_failed(self,message):
        self.status.setText(message)
        if self.history_run_name:
            self.record_history(self.history_run_name,"Failed",None,None,
                                max(0,monotonic()-self.started_at))

    def run(self):
        if self.thread is not None or self.main.thread is not None or self.main.navigation.thread is not None or self.main.website_analysis.thread is not None:
            return
        if self.editing_id:
            self.status.setText("Update Stage Rules before running.")
            return
        errors = validate_stages(self.stages)
        if errors:
            self.status.setText("\n".join(errors))
            return
        from universal_scraper_builder.core.transformations import custom_sources, approve_custom_code
        codes = list(dict.fromkeys(code for stage in self.stages if stage.enabled for code in custom_sources(stage.config.selectors)))
        if codes:
            if QMessageBox.warning(self, "Authorise custom Python", "Run only trusted code. It has your account permissions.\n\n" + "\n\n".join(codes), QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
            try:
                for code in codes:
                    approve_custom_code(code)
            except ValueError as exc:
                self.status.setText(str(exc))
                return
        self.report = None
        self.report_stage_snapshot = None
        self.main.workflow_results.clear()
        self.activity.clear()
        self.thread = QThread(self)
        self.worker = WorkflowWorker(self.stages)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.activity.appendPlainText)
        self.worker.monitor.connect(self.monitor_event)
        self.worker.waiting.connect(self.resume_button.setEnabled)
        self.worker.result.connect(self.show_report)
        self.worker.failed.connect(self.run_failed)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.finish_run)
        self.thread.finished.connect(self.thread.deleteLater)
        self.sync_controls()
        self.stop_button.setEnabled(True)
        self.main.start_btn.setEnabled(False)
        self.status.setText("Running workflow...")
        self.worker_table.setRowCount(0)
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self.started_at = monotonic()
        name=self.workflow_name.text().strip()
        self.history_run_name=name if self.saved_snapshot == (name,self.stages) else ''
        self.timer.start()
        self.thread.start()

    def stop(self):
        if self.worker and self.thread and self.thread.isRunning():
            self.worker.cancel.set()
            self.stop_button.setEnabled(False)
            self.status.setText("Stopping after active requests...")

    def update_elapsed(self):
        if self.started_at is not None:
            self.elapsed.setText(f"Elapsed: {monotonic()-self.started_at:.1f} s")

    @Slot(object)
    def monitor_event(self, event):
        kind = event["kind"]
        if kind == "stage":
            self.progress_label.setText(event["name"] + f": 0 / {event['total']} inputs")
            self.progress_bar.setRange(0, max(1,event["total"]))
            self.progress_bar.setValue(0)
            self.worker_table.setRowCount(event["workers"])
            for i in range(event["workers"]):
                for j, value in enumerate([i+1, "Idle", "", ""]):
                    self.worker_table.setItem(i,j,QTableWidgetItem(str(value)))
        elif kind == "worker":
            row = event["slot"]
            if row < self.worker_table.rowCount():
                for j, value in enumerate([row+1, event["status"], event.get("input",""), event.get("url","")]):
                    item = QTableWidgetItem(str(value))
                    item.setToolTip(str(value))
                    self.worker_table.setItem(row,j,item)
        elif kind == "progress":
            self.progress_bar.setValue(event["done"])
            self.progress_label.setText(self.progress_label.text().split(": ",1)[0] + f": {event['done']} / {event['total']} inputs")

    @Slot(object)
    def show_report(self, report):
        self.report = report
        self.report_stage_snapshot = deepcopy(self.worker.stages) if self.worker is not None else None
        self.main.workflow_results.set_report(report)
        self.status.setText("Workflow " + report["status"])
        if self.history_run_name:
            records,errors=summarize(report)
            self.record_history(self.history_run_name,report["status"].capitalize(),records,errors,max(0,monotonic()-self.started_at))
        for stage in report["stages"]:
            self.activity.appendPlainText(f"{stage['name']}: {stage['processed']}/{stage['inputs']} inputs, {len(stage['records'])} records, {len(stage['errors'])} errors")

    @Slot()
    def finish_run(self):
        self.timer.stop()
        self.update_elapsed()
        self.worker = None
        self.thread = None
        self.sync_controls()
        self.stop_button.setEnabled(False)
        self.resume_button.setEnabled(False)
        self.main.start_btn.setEnabled(True)

    def export_report(self):
        if self.report is None:
            self.status.setText("Run a workflow first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export workflow results", self.main.default_export_path("workflow_results.json"), "JSON (*.json)")
        if path:
            try:
                from pathlib import Path
                Path(path).write_text(json.dumps(self.report, indent=2, ensure_ascii=False), encoding="utf-8")
                self.activity.appendPlainText("Exported " + path)
            except OSError as exc:
                self.status.setText(str(exc))

    def verify_scraper(self):
        if self.editing_id or self.thread is not None or self.main.thread is not None or self.main.navigation.thread is not None or self.main.website_analysis.thread is not None:
            return
        try:
            stages=bounded_stages(self.stages)
        except ValueError as exc:
            QMessageBox.warning(self,'Verification',str(exc))
            return
        if QMessageBox.question(self,'Live verification','Run a bounded internal workflow and its standalone export? Up to two root pages and three inputs per child stage, twice. Current settings are unchanged.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        self.verification_report=None
        self.activity.clear()
        self.thread=QThread(self)
        self.worker=VerificationWorker(stages)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.activity.appendPlainText)
        self.worker.result.connect(self.store_verification)
        self.worker.failed.connect(self.status.setText)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.finish_verification)
        self.thread.finished.connect(self.thread.deleteLater)
        self.sync_controls()
        self.stop_button.setEnabled(True)
        self.main.start_btn.setEnabled(False)
        self.status.setText('Verifying scraper...')
        self.started_at=monotonic()
        self.timer.start()
        self.thread.start()

    @Slot(object)
    def store_verification(self,report):
        self.verification_report=report

    @Slot()
    def finish_verification(self):
        self.finish_run()
        if self.verification_report is not None:
            self.status.setText('Verification complete')
            VerificationDialog(self.verification_report,self).exec()

    def preview_code(self):
        if self.editing_id or self.thread is not None:
            return
        try:
            script = generate_workflow_script(self.stages)
        except Exception as exc:
            QMessageBox.warning(self, "Workflow export", str(exc))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Workflow Python Code Preview")
        dialog.resize(1050, 750)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Standalone Python preview. Export the complete workflow as a single Python file."))
        editor = QPlainTextEdit()
        editor.setReadOnly(True)
        editor.setPlainText(script)
        layout.addWidget(editor, 1)
        bar = QHBoxLayout()
        def save():
            path, _ = QFileDialog.getSaveFileName(dialog, "Export workflow", self.main.default_export_path("workflow_scraper.py"), "Python (*.py)")
            if path:
                try:
                    export_workflow(self.stages, path)
                    self.status.setText("Exported workflow: " + path)
                    QMessageBox.information(dialog, "Workflow export", "Saved " + path)
                except Exception as exc:
                    QMessageBox.warning(dialog, "Workflow export", str(exc))
        for label, action in [("Export Standalone .py", save),
                              ("Close", dialog.accept)]:
            button = QPushButton(label)
            button.clicked.connect(action)
            bar.addWidget(button)
        layout.addLayout(bar)
        dialog.exec()
