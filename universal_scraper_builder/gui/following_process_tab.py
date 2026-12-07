"""UI-first, single-page named extraction draft."""
import json
from pathlib import Path
from threading import Event
from PySide6.QtCore import QObject, QThread, Signal, Slot, Qt, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QPlainTextEdit, QSplitter, QFileDialog, QMessageBox,
    QTabWidget, QScrollArea, QSpinBox, QProgressBar, QTreeWidget, QTreeWidgetItem, QInputDialog, QDialog, QFormLayout, QDialogButtonBox, QCheckBox, QMenu, QGroupBox, QGridLayout, QSizePolicy,
    )
from ..core.fetch import fetch, validate_url
from ..core.following_process import validate_field, make_config, extract_named, generate_named_script
from .visual_inspector import VisualInspector
from ..core.process_plan import PageDraft, build_stages, describe_plan, coverage_summary, progress_view, MAX_STAGES
from ..core.workflow import run_workflow
from ..core.process_storage import save_process, load_process
from ..core.process_output import format_process_report
from ..core.transformations import apply_transformations
from ..core.workflow_export import generate_workflow_script
from urllib.parse import urljoin

class CaptureInspector(VisualInspector):
    captured = Signal(str, str, str, str, bool)
    candidates = Signal(object)

    def receive(self, raw, generation):
        previous = self.last_result
        super().receive(raw, generation)
        if self.last_result != previous and self.selected_data:
            self.candidates.emit(self.selected_data.get('containers', []))

    def __init__(self, url_provider, parent=None):
        super().__init__(url_provider, parent, custom_fields=True, external_panel=True)

    def assign(self):
        if not self.inspect_button.isEnabled() or not self.selected_data:
            self.status.setText("Click an element on the loaded page first.")
            return
        self.captured.emit(self.field_name.text(), self.selector.text(), self.attribute.currentText(), self.browser.url().toString(), self.resolve_urls.isChecked())

    def assign_container(self):
        self.status.setText("Record grouping is not part of this single-page draft yet.")

class ConnectionWorker(QObject):
    result = Signal(str)
    finished = Signal()

    def __init__(self, url, mode):
        super().__init__()
        self.url, self.mode = url, mode
        self.cancelled = Event()

    @Slot()
    def run(self):
        try:
            page = fetch(self.url, self.mode, cancel=self.cancelled)
            status = str(page.status_code) if page.status_code is not None else "not available"
            self.result.emit(f"Connection retrieved HTML using {self.mode}; HTTP status: {status}; {len(page.html)} characters. Content and access permissions still need review.")
        except InterruptedError:
            self.result.emit("Connection test stopped.")
        except Exception as exc:
            self.result.emit(f"Connection test failed ({self.mode}): {exc}")
        finally:
            self.finished.emit()


class FollowingTestWorker(QObject):
    result = Signal(object)
    progress = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, config, output_format='staged'):
        super().__init__()
        self.config = config
        self.output_format = output_format
        self.cancelled = Event()

    @Slot()
    def run(self):
        try:
            report = run_workflow(self.config, self.cancelled, monitor=self.progress.emit)
            report = format_process_report(report, self.config, self.output_format)
            self.result.emit(report)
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
        self.drafts = [PageDraft("Directory")]
        self.active_stage = 0
        self.thread = None
        self.worker = None
        self.inspector = None
        self.preview_ready = False
        self.run_stages = []
        self.run_stage_index = 0
        self.stopping = False
        self.run_outcome = ''
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.com/")
        self.mode = QComboBox()
        self.mode.addItem("Requests", "requests")
        self.mode.addItem("Selenium", "selenium")
        self.load_button = QPushButton("Load Website")
        self.load_button.clicked.connect(self.load)
        self.preview_saved_button = QPushButton('Preview Saved Page')
        self.preview_saved_button.clicked.connect(self.preview_saved_page)
        self.connection_button = QPushButton('Test Website Connection')
        self.connection_button.clicked.connect(self.test_connection)
        self.url.returnPressed.connect(self.load)
        for w in (QLabel("URL:"), self.url, QLabel("Script method:"), self.mode, self.load_button, self.connection_button):
            bar.addWidget(w, 1 if w is self.url else 0)
        layout.addLayout(bar)
        config_bar = QHBoxLayout()
        self.save_config_button = QPushButton("Save Process")
        self.open_config_button = QPushButton("Load Process")
        self.save_config_button.clicked.connect(self.save_draft)
        self.open_config_button.clicked.connect(self.open_draft)
        self.config_path = None
        self.config_label = QLabel("Unsaved process")
        self.new_process_button = QPushButton('New / Clear Process')
        self.new_process_button.clicked.connect(self.new_process)
        config_bar.addWidget(self.new_process_button)
        config_bar.addWidget(self.save_config_button)
        config_bar.addWidget(self.open_config_button)
        config_bar.addWidget(self.config_label)
        config_bar.addWidget(QLabel("|"))
        config_bar.addWidget(self.preview_saved_button)
        config_bar.addStretch(1)
        layout.addLayout(config_bar)
        note = QLabel("Load a visual preview, enable Inspect Elements, click an element, choose its attribute, enter New field name and click Add Field. Test Fields uses the selected Requests/Selenium method, not the embedded browser session.")
        note.setWordWrap(True)
        layout.addWidget(note)
        split = QSplitter()
        split.setChildrenCollapsible(False)
        self.preview_host = QWidget()
        self.preview_layout = QVBoxLayout(self.preview_host)
        self.placeholder = QLabel("Enter a website URL and click Load Website.")
        self.preview_layout.addWidget(self.placeholder)
        split.addWidget(self.preview_host)
        self.sidebar = QTabWidget()
        self.sidebar.setMinimumWidth(310)
        self.sidebar.setUsesScrollButtons(True)
        self.capture_scroll = QScrollArea()
        self.capture_scroll.setWidgetResizable(True)
        self.sidebar.addTab(self.capture_scroll, "Inspect")
        panel = QWidget()
        right = QVBoxLayout(panel)
        right.addWidget(QLabel("Captured fields (single page)"))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Name", "CSS selector", "Attribute", "Type", "Required", "Scope"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        right.addWidget(self.table)
        self.skip_empty = QCheckBox("Skip completely empty records")
        self.skip_empty.toggled.connect(self.quality_changed)
        right.addWidget(self.skip_empty)
        self.required_button = QPushButton("Toggle Required Field")
        self.required_button.clicked.connect(self.toggle_required)
        right.addWidget(self.required_button)
        self.inherited_button = QPushButton("Toggle Parent Group Field")
        self.inherited_button.clicked.connect(self.toggle_inherited)
        right.addWidget(self.inherited_button)
        actions = QHBoxLayout()
        self.remove_button = QPushButton("Remove Field")
        self.remove_button.clicked.connect(self.remove)
        self.clear_button = QPushButton("Clear Fields")
        self.clear_button.clicked.connect(self.clear)
        actions.addWidget(self.remove_button)
        actions.addWidget(self.clear_button)
        right.addLayout(actions)
        edit_actions = QHBoxLayout()
        self.edit_button = QPushButton('Rename Field')
        self.edit_button.clicked.connect(self.rename_field)
        self.up_button = QPushButton('Move Up')
        self.up_button.clicked.connect(lambda: self.move_field(-1))
        self.down_button = QPushButton('Move Down')
        self.down_button.clicked.connect(lambda: self.move_field(1))
        for button in (self.edit_button, self.up_button, self.down_button):
            edit_actions.addWidget(button)
        right.addLayout(edit_actions)
        self.properties_button = QPushButton('Edit Field / Cleanup')
        self.properties_button.clicked.connect(self.edit_field)
        right.addWidget(self.properties_button)
        self.table.cellDoubleClicked.connect(lambda *_: self.edit_field())
        self.test_button = QPushButton("Run Selected Mode")
        self.test_button.clicked.connect(self.test)
        self.stop_button = QPushButton("Stop Test")
        self.stop_button.clicked.connect(self.stop)
        self.stop_button.setEnabled(False)
        self.code_button = QPushButton("Generate Python Script")
        self.code_button.clicked.connect(self.generate)
        self.export_button = QPushButton("Export Python Script")
        self.export_button.clicked.connect(self.export)
        right.addWidget(self.test_button)
        right.addWidget(self.stop_button)
        self.status = QLabel("No fields captured.")
        self.status.setWordWrap(True)
        self.sidebar.addTab(panel, "Fields (0)")
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        results_panel = QWidget()
        results_layout = QVBoxLayout(results_panel)
        self.quality_label = QLabel("")
        self.quality_label.setWordWrap(True)
        results_layout.addWidget(self.quality_label)
        results_layout.addWidget(self.output, 1)
        self.results_stop = QPushButton("Stop Test")
        self.results_stop.clicked.connect(self.stop)
        self.results_stop.setEnabled(False)
        results_layout.addWidget(self.results_stop)
        self.sidebar.addTab(results_panel, "Results")
        code_panel = QWidget()
        code_layout = QVBoxLayout(code_panel)
        self.output_format = QComboBox()
        self.output_format.addItem("Separate stages (diagnostic report)", "staged")
        self.output_format.addItem("Combined root records", "combined")
        self.output_format.addItem("Nested records and linked details", "nested")
        code_layout.addWidget(QLabel("Run / export JSON format"))
        code_layout.addWidget(self.output_format)
        code_layout.addWidget(self.code_button)
        code_layout.addWidget(self.export_button)
        self.code_output = QPlainTextEdit()
        self.code_output.setReadOnly(True)
        code_layout.addWidget(self.code_output, 1)
        self.sidebar.addTab(code_panel, "Python")
        plan_panel = QWidget()
        plan = QVBoxLayout(plan_panel)
        plan.setContentsMargins(5, 5, 5, 5)
        plan.setSpacing(8)

        def section(title):
            group = QGroupBox(title)
            layout = QVBoxLayout(group)
            layout.setContentsMargins(8, 12, 8, 8)
            layout.setSpacing(5)
            plan.addWidget(group)
            return layout

        stage_section = section('1. Page / stage')
        self.stage_choice = QComboBox()
        self.stage_choice.addItem("1. Directory")
        self.stage_choice.currentIndexChanged.connect(self.switch_stage)
        stage_section.addWidget(self.stage_choice)
        records_section = section("2. Repeating records")
        self.container_choices = QComboBox()
        self.container_choices.setEditable(True)
        self.container_choices.addItem("")
        record_hint = QLabel("Inspect an example item, then select its repeating container.")
        record_hint.setWordWrap(True)
        records_section.addWidget(record_hint)
        self.container_choices.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.container_choices.setMinimumContentsLength(12)
        records_section.addWidget(self.container_choices)
        self.use_container = QPushButton("Use repeating record")
        self.use_container.clicked.connect(self.set_container)
        record_buttons = QHBoxLayout()
        record_buttons.addWidget(self.use_container)
        self.clear_container = QPushButton("Use whole page")
        self.clear_container.clicked.connect(self.unset_container)
        record_buttons.addWidget(self.clear_container)
        records_section.addLayout(record_buttons)
        group_hint = QLabel("Optional: choose an enclosing group for inherited fields (e.g. category heading).")
        group_hint.setWordWrap(True)
        records_section.addWidget(group_hint)
        self.parent_selector = QLineEdit()
        self.parent_selector.setPlaceholderText("Parent group CSS selector")
        self.parent_selector.setReadOnly(True)
        records_section.addWidget(self.parent_selector)
        parent_buttons = QHBoxLayout()
        self.use_parent = QPushButton("Use candidate as parent")
        self.use_parent.clicked.connect(self.set_parent_group)
        self.clear_parent = QPushButton("Clear parent")
        self.clear_parent.clicked.connect(self.unset_parent_group)
        parent_buttons.addWidget(self.use_parent)
        parent_buttons.addWidget(self.clear_parent)
        records_section.addLayout(parent_buttons)
        pagination_section = section('3. Pagination')
        self.next_button = QPushButton("Use selected link as Next Page")
        self.next_button.clicked.connect(self.set_next)
        self.pages = QSpinBox()
        self.pages.setRange(1, 100)
        self.pages.valueChanged.connect(self.set_limits)
        page_row = QHBoxLayout()
        page_row.addWidget(QLabel("Maximum pages:"), 1)
        self.pages.setToolTip("Maximum pages per input URL")
        page_row.addWidget(self.pages)
        pagination_section.addLayout(page_row)
        self.clear_next = QPushButton("Remove pagination")
        self.clear_next.clicked.connect(self.unset_next)
        next_row = QHBoxLayout()
        self.next_button.setText('Use link as Next Page')
        self.clear_next.setText('Remove')
        self.clear_next.setToolTip('Remove pagination')
        next_row.addWidget(self.next_button, 1)
        next_row.addWidget(self.clear_next)
        pagination_section.addLayout(next_row)
        linked_section = section('4. Linked page stages')
        self.follow_field = QComboBox()
        linked_section.addWidget(QLabel("URL field to follow"))
        self.follow_field.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.follow_field.setMinimumContentsLength(12)
        linked_section.addWidget(self.follow_field)
        self.detail_button = QPushButton("Add linked stage")
        self.detail_button.clicked.connect(self.add_detail)
        linked_section.addWidget(self.detail_button)
        self.remove_stage_button = QPushButton('Remove stage and dependents')
        self.remove_stage_button.clicked.connect(self.remove_stage)
        linked_section.addWidget(self.remove_stage_button)
        self.inputs = QSpinBox()
        self.inputs.setRange(1, 1000)
        self.inputs.setValue(1000)
        self.inputs.valueChanged.connect(self.set_limits)
        cap_row = QHBoxLayout()
        cap_row.addWidget(QLabel("Maximum detail URLs:"), 1)
        cap_row.addWidget(self.inputs)
        linked_section.addLayout(cap_row)
        run_section = section("5. Run / export settings")
        self.execution = QComboBox()
        self.execution.addItem("Follow all discovered URLs (up to safety cap)", "full")
        self.execution.addItem("Test a sample of detail URLs", "sample")
        self.execution.addItem("Directory only", "directory")
        self.sample_size = QSpinBox()
        self.sample_size.setRange(1, 1000)
        self.sample_size.setValue(5)
        self.sample_size.setEnabled(False)
        self.execution.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.execution.setMinimumContentsLength(14)
        run_section.addWidget(self.execution)
        sample_row = QHBoxLayout()
        sample_row.addWidget(QLabel("Sample size:"), 1)
        sample_row.addWidget(self.sample_size)
        run_section.addLayout(sample_row)
        tree_section = section("6. Process sequence")
        self.execution.currentIndexChanged.connect(self.execution_changed)
        self.sample_size.valueChanged.connect(self.execution_changed)
        self.plan_output = QTreeWidget()
        self.plan_output.setHeaderLabels(['Process step', 'Configuration'])
        self.plan_output.setMinimumHeight(190)
        self.plan_output.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.plan_output.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.plan_output.itemDoubleClicked.connect(self.open_step)
        self.plan_output.setContextMenuPolicy(Qt.CustomContextMenu)
        self.plan_output.customContextMenuRequested.connect(self.step_menu)
        tree_section.addWidget(self.plan_output, 1)
        tree_hint = QLabel('Right-click a step to edit or remove it.')
        tree_hint.setWordWrap(True)
        tree_section.addWidget(tree_hint)
        self.run_plan = QPushButton("Run Selected Mode")
        self.run_plan.clicked.connect(self.test)
        plan.addWidget(self.run_plan)
        plan.setStretch(plan.count()-2, 1)
        plan_scroll = QScrollArea()
        plan_scroll.setWidgetResizable(True)
        plan_scroll.setWidget(plan_panel)
        self.sidebar.addTab(plan_scroll, "Process")
        self.plan_panel = plan_panel
        self.update_plan()
        split.addWidget(self.sidebar)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([950, 350])
        layout.addWidget(split, 1)
        layout.addWidget(self.status)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        self.progress_bar.hide()
        layout.addWidget(self.progress_bar)
        self.run_status = QLabel('')
        self.run_status.setWordWrap(True)
        self.run_status.hide()
        layout.addWidget(self.run_status)
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.output_format.currentIndexChanged.connect(self.invalidate)

    def execution_changed(self, *_args):
        self.sample_size.setEnabled(self.execution.currentData() == "sample")
        self.invalidate()
        self.update_plan()

    def mode_changed(self, *_args):
        self.drafts[self.active_stage].mode = self.mode.currentData()
        self.invalidate()
        self.update_plan()

    def update_plan(self):
        self.plan_output.clear()
        for index, draft in enumerate(self.drafts):
            root = QTreeWidgetItem([f"{index + 1}. {draft.name}", draft.mode])
            root.setData(0, Qt.UserRole, (index, -1))
            self.plan_output.addTopLevelItem(root)
            root.addChild(QTreeWidgetItem(["Load page" if index == 0 else "Follow URLs", draft.url if index == 0 else draft.source_field]))
            group = QTreeWidgetItem(["For each record" if draft.container else "Extract page fields", draft.container])
            if draft.parent_group:
                parent_item = QTreeWidgetItem(["For each parent group", draft.parent_group])
                root.addChild(parent_item)
                parent_item.addChild(group)
            else:
                parent_item = group
                root.addChild(group)
            if draft.container:
                group.setData(0, Qt.UserRole, (index, -2))
            for row, field in enumerate(draft.fields):
                item = QTreeWidgetItem([field.name, field.selector + " · " + field.attribute + (f" · {len(field.transformations)} cleanup steps" if field.transformations else "")])
                item.setData(0, Qt.UserRole, (index, row))
                (parent_item if field.name in draft.inherited_fields else group).addChild(item)
            if draft.next_selector:
                next_item = QTreeWidgetItem(["Follow next page", f"{draft.next_selector} · max {draft.max_pages}"])
                next_item.setData(0, Qt.UserRole, (index, -3))
                root.addChild(next_item)
        self.plan_output.addTopLevelItem(QTreeWidgetItem(["Run / export", self.execution.currentText()]))
        self.plan_output.expandAll()
        old = self.follow_field.currentText()
        self.follow_field.clear()
        self.follow_field.addItems([f.name for f in self.drafts[self.active_stage].fields if f.as_url and f.attribute == "href"])
        if old:
            self.follow_field.setCurrentText(old)
        self.detail_button.setEnabled(self.active_stage == len(self.drafts)-1 and len(self.drafts) < MAX_STAGES)
        self.remove_stage_button.setEnabled(self.active_stage > 0)
        d = self.drafts[self.active_stage]
        self.parent_selector.setText(d.parent_group)
        self.pages.blockSignals(True)
        self.pages.setValue(d.max_pages)
        self.pages.blockSignals(False)
        self.inputs.blockSignals(True)
        self.inputs.setValue(d.max_inputs)
        self.inputs.blockSignals(False)
        self.inputs.setEnabled(self.active_stage > 0)

    def show_candidates(self, rows):
        self.container_choices.clear()
        for row in rows:
            self.container_choices.addItem(row["selector"] + "  (" + str(row["count"]) + " matches)", row["selector"])
        if not rows:
            self.container_choices.addItem("")

    def set_container(self):
        try:
            from soupsieve import compile as compile_selector
            selector = self.container_choices.currentData() if self.container_choices.currentText() == self.container_choices.itemText(self.container_choices.currentIndex()) else self.container_choices.currentText()
            if not selector:
                raise ValueError("Inspect a repeating item first.")
            compile_selector(selector)
            self.drafts[self.active_stage].container = selector
            self.invalidate()
            self.update_plan()
            if self.inspector:
                self.inspector.js("window.__usbInspector ? JSON.stringify(window.__usbInspector.select(" + json.dumps(selector) + ")) : null", self.inspector.highlight_result)
        except Exception as exc:
            self.status.setText(str(exc))

    def set_parent_group(self):
        from soupsieve import compile as compile_selector
        try:
            draft = self.drafts[self.active_stage]
            if not draft.container:
                raise ValueError("Set the child repeating record first.")
            selector = self.container_choices.currentData() if self.container_choices.currentText() == self.container_choices.itemText(self.container_choices.currentIndex()) else self.container_choices.currentText()
            if not selector or selector == draft.container:
                raise ValueError("Choose an enclosing group distinct from the child record.")
            compile_selector(selector)
            draft.parent_group = selector
            self.refresh()
        except Exception as exc:
            self.status.setText(str(exc))

    def unset_parent_group(self):
        draft = self.drafts[self.active_stage]
        draft.parent_group = ""
        draft.inherited_fields.clear()
        self.refresh()

    def unset_container(self):
        self.drafts[self.active_stage].container = ""
        self.unset_parent_group()
        self.invalidate()
        self.update_plan()

    def selected_link(self):
        if not self.preview_ready or not self.inspector or not self.inspector.inspect_button.isEnabled() or not self.inspector.selected_data.get("attributes", {}).get("href"):
            raise ValueError("Inspect a link with an href first.")
        if self.bound_url != self.inspector.browser.url().toString():
            raise ValueError("Return to the current draft page first.")
        return self.inspector.selected_data["attributes"]["href"]

    def set_next(self):
        try:
            self.selected_link()
            selector = self.inspector.selector.text().strip()
            from soupsieve import compile as compile_selector
            compile_selector(selector)
            self.drafts[self.active_stage].next_selector = selector
            self.drafts[self.active_stage].max_pages = max(2, self.pages.value())
            self.invalidate()
            self.update_plan()
        except Exception as exc:
            self.status.setText(str(exc))

    def unset_next(self):
        d = self.drafts[self.active_stage]
        d.next_selector = ""
        d.max_pages = 1
        self.invalidate()
        self.update_plan()

    def set_limits(self, *_args):
        d = self.drafts[self.active_stage]
        d.max_pages = self.pages.value()
        d.max_inputs = self.inputs.value()
        self.invalidate()
        self.update_plan()

    def add_detail(self):
        try:
            if self.active_stage != len(self.drafts)-1 or len(self.drafts) >= MAX_STAGES:
                raise ValueError("Add stages from the last page, up to five stages.")
            name = self.follow_field.currentText()
            field = next((f for f in self.fields if f.name == name and f.as_url and f.attribute == "href"), None)
            if not field:
                raise ValueError("Capture a URL field using href and Resolve relative URLs.")
            href = self.selected_link()
            if self.inspector.selected_data.get("selector") != field.selector:
                raise ValueError("Inspect an example of the chosen URL field again.")
            url = validate_url(urljoin(self.bound_url, href))
            index = len(self.drafts)
            label = "Details" if index == 1 else f"Details {index}"
            self.drafts.append(PageDraft(label, url=url, mode=self.mode.currentData(), source_field=name))
            self.stage_choice.addItem(f"{index+1}. {label}")
            self.stage_choice.setCurrentIndex(index)
        except Exception as exc:
            self.status.setText(str(exc))

    def remove_stage(self):
        index = self.active_stage
        self.remove_stage_at(index)

    def remove_stage_at(self, index):
        if not 0 < index < len(self.drafts) or self.thread is not None:
            return
        if QMessageBox.question(self, "Remove stages?", "Remove this stage and all later dependent stages?") != QMessageBox.Yes:
            return
        del self.drafts[index:]
        self.stage_choice.blockSignals(True)
        while self.stage_choice.count() > index:
            self.stage_choice.removeItem(self.stage_choice.count()-1)
        self.stage_choice.setCurrentIndex(index-1)
        self.stage_choice.blockSignals(False)
        self.switch_stage(index-1, preview=False)
        self.reset_preview_and_run('Stages removed. Click Preview Saved Page to display the website.')
        self.sidebar.setCurrentIndex(4)
        self.status.setText('Dependent stages removed.')

    def switch_stage(self, index, preview=True):
        if not 0 <= index < len(self.drafts):
            return
        self.active_stage = index
        draft = self.drafts[index]
        self.fields = draft.fields
        self.bound_url = draft.url
        self.url.setText(draft.url)
        self.mode.blockSignals(True)
        self.mode.setCurrentIndex(self.mode.findData(draft.mode))
        self.mode.blockSignals(False)
        self.container_choices.clear()
        self.container_choices.addItem(draft.container)
        self.refresh()
        if preview and draft.url:
            self.show_preview(draft.url)
            self.sidebar.setCurrentIndex(0)

    def invalidate(self, *_args):
        self.quality_label.clear()
        self.output.clear()
        self.code_output.clear()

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
        if self.active_stage < len(self.drafts)-1:
            if QMessageBox.question(self, "Replace stage?", "Loading a different page removes all later dependent stages. Continue?") != QMessageBox.Yes:
                return
            del self.drafts[self.active_stage+1:]
            self.stage_choice.blockSignals(True)
            while self.stage_choice.count() > len(self.drafts):
                self.stage_choice.removeItem(self.stage_choice.count()-1)
            self.stage_choice.blockSignals(False)
        draft = self.drafts[self.active_stage]
        draft.fields.clear()
        draft.required_fields.clear()
        draft.inherited_fields.clear()
        draft.parent_group = ""
        draft.container = ""
        draft.next_selector = ""
        draft.max_pages = 1
        draft.url = url
        draft.mode = self.mode.currentData()
        self.fields = draft.fields
        self.bound_url = url
        self.refresh()
        self.show_preview(url)
        self.sidebar.setCurrentIndex(0)

    def show_preview(self, url):
        self.ensure_inspector()
        self.placeholder.hide()
        self.inspector.show()
        self.preview_ready = True
        self.capture_scroll.setEnabled(True)
        self.inspector.navigate(url)

    def ensure_inspector(self):
        if self.inspector is None:
            self.placeholder.hide()
            self.inspector = CaptureInspector(self.url.text, self)
            self.inspector.captured.connect(self.capture)
            self.inspector.candidates.connect(self.show_candidates)
            self.preview_layout.addWidget(self.inspector)
            self.capture_scroll.setWidget(self.inspector.inspector_panel)
            self.inspector.inspector_panel.show()

    def save_draft(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save teaching process", str(self.config_path or self.main.default_export_path("website_process.json")), "Process JSON (*.json)")
        if not path:
            return
        try:
            save_process(path, self.drafts, self.execution.currentData(), self.sample_size.value(), self.output_format.currentData())
            self.config_path = Path(path)
            self.config_label.setText(self.config_path.name)
            self.status.setText("Process saved: " + path)
        except Exception as exc:
            self.status.setText("Save failed: " + str(exc))

    def open_draft(self):
        if self.thread is not None:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Load teaching process", str(self.config_path or self.main.default_export_path("website_process.json")), "Process JSON (*.json)")
        if not path:
            return
        try:
            drafts, mode, sample, output_format = load_process(path, include_output=True)
        except Exception as exc:
            self.status.setText("Load failed: " + str(exc))
            return
        if any(d.url or d.fields for d in self.drafts) and QMessageBox.question(self, "Replace process?", "Replace the current teaching process? Unsaved changes will be lost.") != QMessageBox.Yes:
            return
        self.drafts = drafts
        self.stage_choice.blockSignals(True)
        self.stage_choice.clear()
        for i, draft in enumerate(drafts):
            self.stage_choice.addItem(f"{i+1}. {draft.name}")
        self.stage_choice.setCurrentIndex(0)
        self.stage_choice.blockSignals(False)
        self.execution.blockSignals(True)
        self.sample_size.blockSignals(True)
        self.execution.setCurrentIndex(self.execution.findData(mode))
        self.sample_size.setValue(sample)
        self.execution.blockSignals(False)
        self.sample_size.blockSignals(False)
        self.sample_size.setEnabled(mode == "sample")
        self.output_format.setCurrentIndex(self.output_format.findData(output_format))
        self.config_path = Path(path)
        self.config_label.setText(self.config_path.name)
        self.switch_stage(0, preview=False)
        self.reset_preview_and_run('Saved process loaded. Click Preview Saved Page to display the website.')
        self.sidebar.setCurrentIndex(4)
        self.status.setText("Process loaded. Use Preview Saved Page to inspect, or run/export directly.")

    def reset_preview_and_run(self, message):
        self.preview_ready = False
        if self.inspector:
            self.inspector.stop()
            self.inspector.hide()
        self.preview_host.show()
        self.placeholder.setText(message)
        self.placeholder.show()
        self.capture_scroll.setEnabled(False)
        self.invalidate()
        self.run_stages = []
        self.run_stage_index = 0
        self.stopping = False
        self.run_outcome = ''
        self.progress_bar.reset()
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setFormat('%p%')
        self.progress_bar.hide()
        self.run_status.clear()
        self.run_status.hide()

    def new_process(self):
        if self.thread is not None:
            return
        if QMessageBox.question(self, "Clear process?", "Clear the entire current teaching process? Saved files on disk will not be deleted.") != QMessageBox.Yes:
            return
        self.drafts = [PageDraft("Directory")]
        self.stage_choice.blockSignals(True)
        self.stage_choice.clear()
        self.stage_choice.addItem("1. Directory")
        self.stage_choice.setCurrentIndex(0)
        self.stage_choice.blockSignals(False)
        self.active_stage = 0
        self.execution.blockSignals(True)
        self.sample_size.blockSignals(True)
        self.execution.setCurrentIndex(self.execution.findData("full"))
        self.sample_size.setValue(5)
        self.execution.blockSignals(False)
        self.sample_size.blockSignals(False)
        self.sample_size.setEnabled(False)
        self.output_format.setCurrentIndex(self.output_format.findData("staged"))
        self.config_path = None
        self.config_label.setText("Unsaved process")
        self.switch_stage(0, preview=False)
        self.reset_preview_and_run("Enter a website URL and click Load Website.")
        self.sidebar.setCurrentIndex(4)
        self.status.setText("New empty process. Saved files retained.")

    def step_menu(self, pos):
        if self.thread is not None:
            return
        item = self.plan_output.itemAt(pos)
        if item is None:
            return
        target = item.data(0, Qt.UserRole)
        if target is None:
            return
        stage, row = target
        menu = QMenu(self.plan_output)
        edit = menu.addAction("Edit Field / Cleanup") if row >= 0 else None
        label = ("Delete Field" if row >= 0 else "Remove Repeating Group" if row == -2
                 else "Remove Pagination" if row == -3 else "Clear Entire Process" if stage == 0
                 else "Delete Stage and Dependent Stages")
        delete = menu.addAction(label)
        choice = menu.exec(self.plan_output.viewport().mapToGlobal(pos))
        if choice is None:
            return
        if edit is not None and choice == edit:
            self.switch_stage(stage, preview=False)
            self.stage_choice.blockSignals(True)
            self.stage_choice.setCurrentIndex(stage)
            self.stage_choice.blockSignals(False)
            self.reset_preview_and_run("Click Preview Saved Page to inspect this stage.")
            self.sidebar.setCurrentIndex(1)
            self.table.selectRow(row)
            self.edit_field()
        elif choice == delete:
            if row == -1:
                if stage == 0:
                    self.new_process()
                else:
                    self.remove_stage_at(stage)
                return
            draft = self.drafts[stage]
            if row >= 0:
                if stage+1 < len(self.drafts) and self.drafts[stage+1].source_field == draft.fields[row].name:
                    self.status.setText("Remove dependent stages before removing their source field.")
                    return
                message = "Delete field " + draft.fields[row].name + "?"
            else:
                message = "Remove pagination?" if row == -3 else "Remove repeating record grouping? Extraction will use the whole page."
            if QMessageBox.question(self, "Delete process step?", message) != QMessageBox.Yes:
                return
            if row >= 0:
                draft.required_fields = [n for n in draft.required_fields if n != draft.fields[row].name]
                draft.inherited_fields = [n for n in draft.inherited_fields if n != draft.fields[row].name]
                del draft.fields[row]
            elif row == -2:
                draft.container = ""
                draft.parent_group = ""
                draft.inherited_fields.clear()
            elif row == -3:
                draft.next_selector = ""
                draft.max_pages = 1
            self.refresh()
            self.reset_preview_and_run("Process updated. Click Preview Saved Page to display the website.")
            self.status.setText("Process step removed.")

    def preview_saved_page(self):
        draft = self.drafts[self.active_stage]
        if not draft.url:
            self.status.setText("No saved URL for this stage.")
            return
        self.show_preview(draft.url)
        self.sidebar.setCurrentIndex(0)

    def capture(self, name, selector, attribute, url, as_url):
        if self.thread is not None or not self.preview_ready:
            return
        if self.fields and url != self.bound_url:
            self.status.setText("Page changed. Clear fields before capturing from a different URL.")
            return
        try:
            field = validate_field(name, selector, attribute, as_url)
            if any(f.name == field.name for f in self.fields):
                raise ValueError("This field name already exists.")
            make_config(url, self.mode.currentData(), self.fields + [field])
        except Exception as exc:
            self.status.setText(str(exc))
            return
        if field.name == 'next_page':
            self.status.setText('Use the Process tab Next Page control instead.')
            return
        self.bound_url = url
        self.drafts[self.active_stage].url = url
        self.fields.append(field)
        self.refresh()
        self.inspector.field_name.clear()
        self.inspector.status.setText(f'Added field: {field.name}. Click another element or choose another attribute.')

    def quality_changed(self, checked):
        self.drafts[self.active_stage].skip_empty_records = checked
        self.invalidate()

    def toggle_required(self):
        if self.thread is not None:
            return
        row = self.table.currentRow()
        if not 0 <= row < len(self.fields):
            return
        names = self.drafts[self.active_stage].required_fields
        name = self.fields[row].name
        if name in names:
            names.remove(name)
        else:
            names.append(name)
        self.refresh()
        self.table.selectRow(row)

    def toggle_inherited(self):
        if self.thread is not None:
            return
        row = self.table.currentRow()
        draft = self.drafts[self.active_stage]
        if not draft.parent_group:
            self.status.setText("Configure a parent group in Process first.")
            return
        if not 0 <= row < len(self.fields):
            return
        name = self.fields[row].name
        if name in draft.inherited_fields:
            draft.inherited_fields.remove(name)
        else:
            draft.inherited_fields.append(name)
        self.refresh()
        self.table.selectRow(row)

    def refresh(self):
        draft = self.drafts[self.active_stage]
        draft.inherited_fields = [n for n in draft.inherited_fields if n in {f.name for f in self.fields}]
        draft.required_fields = [name for name in draft.required_fields if name in {f.name for f in self.fields}]
        self.skip_empty.blockSignals(True)
        self.skip_empty.setChecked(draft.skip_empty_records)
        self.skip_empty.blockSignals(False)
        self.sidebar.setTabText(1, f"Fields ({len(self.fields)})")
        self.table.setRowCount(len(self.fields))
        for row, field in enumerate(self.fields):
            for col, value in enumerate((field.name, field.selector, field.attribute, "URL" if field.as_url else "Text", "Yes" if field.name in draft.required_fields else "No", "Parent" if field.name in draft.inherited_fields else "Record")):
                self.table.setItem(row, col, QTableWidgetItem(value))
        self.invalidate()
        self.status.setText(f"{len(self.fields)} named fields. Draft URL: {self.bound_url or 'not captured'}")
        self.update_plan()

    def open_step(self, item, column):
        if self.thread is not None:
            return
        target = item.data(0, Qt.UserRole)
        if target is None:
            return
        stage, row = target
        self.stage_choice.setCurrentIndex(stage)
        if row >= 0:
            self.sidebar.setCurrentIndex(1)
            self.table.selectRow(row)
        else:
            self.sidebar.setCurrentIndex(4)

    def edit_field(self):
        if self.thread is not None:
            return
        row = self.table.currentRow()
        if not 0 <= row < len(self.fields):
            return
        old = self.fields[row]
        dialog = FieldPropertiesDialog(old, self)
        if dialog.exec() != QDialog.Accepted:
            return
        new = dialog.field
        if new.name == "next_page" or any(f.name == new.name for i, f in enumerate(self.fields) if i != row):
            self.status.setText("Choose a unique, non-reserved field name.")
            return
        child = self.drafts[self.active_stage+1] if self.active_stage+1 < len(self.drafts) else None
        if child and child.source_field == old.name:
            if not new.as_url or new.attribute != "href":
                self.status.setText("A linked field must retain href and URL extraction.")
                return
            child.source_field = new.name
        self.drafts[self.active_stage].inherited_fields = [new.name if n == old.name else n for n in self.drafts[self.active_stage].inherited_fields]
        self.drafts[self.active_stage].required_fields = [new.name if n == old.name else n for n in self.drafts[self.active_stage].required_fields]
        self.fields[row] = new
        self.refresh()
        self.table.selectRow(row)

    def rename_field(self):
        row = self.table.currentRow()
        if not 0 <= row < len(self.fields):
            return
        old = self.fields[row]
        name, ok = QInputDialog.getText(self, "Rename field", "Field name:", text=old.name)
        if not ok:
            return
        try:
            new = validate_field(name, old.selector, old.attribute, old.as_url, old.transformations)
            if new.name == "next_page" or any(f.name == new.name for i, f in enumerate(self.fields) if i != row):
                raise ValueError("Choose a unique, non-reserved field name.")
            self.drafts[self.active_stage].inherited_fields = [new.name if n == old.name else n for n in self.drafts[self.active_stage].inherited_fields]
            self.drafts[self.active_stage].required_fields = [new.name if n == old.name else n for n in self.drafts[self.active_stage].required_fields]
            self.fields[row] = new
            if self.active_stage+1 < len(self.drafts) and self.drafts[self.active_stage+1].source_field == old.name:
                self.drafts[self.active_stage+1].source_field = new.name
            self.refresh()
            self.table.selectRow(row)
        except Exception as exc:
            self.status.setText(str(exc))

    def move_field(self, offset):
        row = self.table.currentRow()
        target = row + offset
        if 0 <= row < len(self.fields) and 0 <= target < len(self.fields):
            self.fields[row], self.fields[target] = self.fields[target], self.fields[row]
            self.refresh()
            self.table.selectRow(target)

    def remove(self):
        if self.thread is not None:
            return
        row = self.table.currentRow()
        if 0 <= row < len(self.fields):
            if self.active_stage+1 < len(self.drafts) and self.fields[row].name == self.drafts[self.active_stage+1].source_field:
                self.status.setText("Remove dependent stages before removing their source field.")
                return
            if QMessageBox.question(self, 'Delete field?', 'Remove selected field?') != QMessageBox.Yes:
                return
            del self.fields[row]
            self.refresh()

    def clear(self):
        if self.active_stage+1 < len(self.drafts):
            self.status.setText("Remove dependent stages before clearing fields.")
            return
        if self.fields and QMessageBox.question(self, "Clear fields?", "Remove all captured fields?") == QMessageBox.Yes:
            self.fields.clear()
            self.refresh()

    def config(self):
        return build_stages(self.drafts, self.execution.currentData(), self.sample_size.value())

    def script(self):
        return generate_workflow_script(self.config(), self.output_format.currentData())

    def generate(self):
        try:
            self.code_output.setPlainText(self.script())
            self.sidebar.setCurrentIndex(3)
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
        for widget in (self.url, self.mode, self.load_button, self.connection_button, self.preview_saved_button, self.save_config_button, self.open_config_button, self.new_process_button, self.skip_empty, self.required_button, self.inherited_button, self.remove_button, self.clear_button, self.edit_button, self.properties_button, self.output_format, self.up_button, self.down_button, self.test_button, self.code_button, self.export_button, self.preview_host, self.capture_scroll, self.plan_panel):
            widget.setEnabled(not active)
        self.stop_button.setEnabled(active)
        self.results_stop.setEnabled(active)
        self.sidebar.setTabEnabled(0, not active)
        self.capture_scroll.setEnabled(not active and self.preview_ready)

    def test_connection(self):
        if self.thread is not None:
            return
        try:
            url = validate_url(self.url.text())
            from urllib.parse import urlsplit
            if urlsplit(url).username is not None or urlsplit(url).password is not None:
                raise ValueError("URLs containing credentials are not supported.")
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.worker = ConnectionWorker(url, self.mode.currentData())
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.result.connect(self.connection_result)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.connection_finished)
        self.thread.finished.connect(self.thread.deleteLater)
        self.busy(True)
        self.status.setText("Testing website connection…")
        self.sidebar.setCurrentIndex(2)
        self.thread.start()

    @Slot(str)
    def connection_result(self, message):
        self.status.setText(message)

    def connection_finished(self):
        self.thread = None
        self.worker = None
        self.busy(False)

    def test(self):
        if self.thread is not None:
            return
        try:
            config = self.config()
        except Exception as exc:
            self.status.setText(str(exc))
            return
        self.output.clear()
        self.run_stages = config
        self.run_stage_index = 0
        self.stopping = False
        self.run_outcome = ''
        self.progress_bar.setFormat('%p%')
        self.progress_bar.setRange(0, 0)
        self.progress_bar.show()
        self.run_status.setText('Starting process…')
        self.run_status.show()
        self.worker = FollowingTestWorker(config, self.output_format.currentData())
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.result.connect(self.show_result)
        self.worker.progress.connect(self.show_progress, Qt.QueuedConnection)
        self.worker.failed.connect(self.show_error)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.finished)
        self.thread.finished.connect(self.thread.deleteLater)
        self.busy(True)
        self.status.setText("Running " + self.execution.currentText() + "...")
        self.sidebar.setCurrentIndex(2)
        self.thread.start()

    @Slot(object)
    def show_progress(self, event):
        if self.stopping or self.run_outcome or not self.run_stages:
            return
        self.run_stage_index, message, done, total = progress_view(event, self.run_stages, self.run_stage_index)
        if message:
            self.run_status.setText(message)
        if total is not None:
            self.progress_bar.setRange(0, total)
            if total:
                self.progress_bar.setValue(done)
                self.progress_bar.setFormat('%v / %m inputs processed')

    def show_result(self, result):
        self.run_outcome = result['status']
        self.run_status.setText(f"{self.run_outcome.capitalize()} — {sum(len(s['pages']) for s in result['stages'])} pages, {sum(len(s['records']) for s in result['stages'])} records, {sum(len(s['errors']) for s in result['stages'])} errors")
        self.output.setPlainText(json.dumps(result, ensure_ascii=False, indent=2))
        summaries = []
        for stage in result["stages"]:
            q = stage.get("quality")
            if q is not None:
                summaries.append(f"{stage['name']}: {q['retained']}/{q['candidates']} retained; {q['empty']} empty; {q['filtered']} filtered.")
                summaries.append("Field matches: " + ", ".join(f"{name}: {count}/{q['candidates']}" for name,count in q["field_matches"].items()))
                missing = [name for name,count in q["field_matches"].items() if count == 0]
                if missing:
                    summaries.append("No values: " + ", ".join(missing))
        self.quality_label.setText("\n".join(summaries))
        coverage = result.get("coverage", [])
        self.status.setText(result["status"] + ". " + ", ".join(f"{s['name']}: {len(s['records'])} records, {len(s['errors'])} errors" for s in result["stages"]) + "".join(f" | {c['stage']}: {c['scheduled']}/{c['discovered']} URLs scheduled, {c['not_scheduled']} skipped by limit" for c in coverage))

    def show_error(self, error):
        self.run_outcome = "failed"
        self.run_status.setText("Test failed: " + error)
        self.status.setText("Test failed: " + error)

    def stop(self):
        if self.worker is not None:
            self.stopping = True
            self.worker.cancelled.set()
            self.run_status.setText('Stopping — waiting for current operation…')
            self.stop_button.setEnabled(False)
            self.results_stop.setEnabled(False)
            self.status.setText("Stop requested; waiting for current operation.")

    def finished(self):
        self.thread = None
        self.worker = None
        self.busy(False)
        if self.run_outcome == 'completed':
            self.progress_bar.setRange(0, 1)
            self.progress_bar.setValue(1)
            self.progress_bar.setFormat('Completed')
        else:
            self.progress_bar.hide()
            if not self.run_outcome:
                self.run_status.setText('Stopped' if self.stopping else 'Process ended without a report')
        self.run_stages = []


class FieldPropertiesDialog(QDialog):
    """Edit declarative extraction settings and preview ordered string cleanup."""
    def __init__(self, field, parent=None):
        super().__init__(parent)
        from copy import deepcopy
        self.setWindowTitle("Edit Field / Cleanup")
        self.resize(650, 600)
        self.steps = deepcopy(field.transformations)
        self.field = None
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(field.name)
        self.selector = QLineEdit(field.selector)
        self.attribute = QLineEdit(field.attribute)
        self.as_url = QCheckBox("Resolve relative URLs")
        self.as_url.setChecked(field.as_url)
        for label, widget in (("Field name", self.name), ("CSS selector", self.selector), ("Attribute", self.attribute)):
            form.addRow(label, widget)
        form.addRow(self.as_url)
        layout.addLayout(form)
        layout.addWidget(QLabel("Cleanup steps (applied in order before URL resolution)"))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Operation", "Parameter A", "Parameter B"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)
        form = QFormLayout()
        self.operation = QComboBox()
        for label, value in (("Trim whitespace","strip"),("Collapse whitespace","collapse_whitespace"),("Remove text","remove"),("Replace text","replace"),("Split and select part","split"),("Lowercase","lower"),("Uppercase","upper"),("Add prefix","prefix"),("Add suffix","suffix")):
            self.operation.addItem(label,value)
        self.a = QLineEdit()
        self.b = QLineEdit()
        form.addRow("Operation", self.operation)
        form.addRow("Parameter A", self.a)
        form.addRow("Parameter B", self.b)
        layout.addLayout(form)
        self.operation.currentIndexChanged.connect(self.parameters)
        bar = QHBoxLayout()
        for label, action in (("Add", self.add_step),("Remove",self.remove_step),("Up",lambda:self.move(-1)),("Down",lambda:self.move(1))):
            button = QPushButton(label)
            button.clicked.connect(action)
            bar.addWidget(button)
        layout.addLayout(bar)
        layout.addWidget(QLabel("Paste a sample extracted value to test cleanup locally:"))
        self.sample = QPlainTextEdit()
        self.sample.setMaximumHeight(85)
        layout.addWidget(self.sample)
        preview = QPushButton("Preview Cleanup")
        preview.clicked.connect(self.preview)
        layout.addWidget(preview)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        self.result.setMaximumHeight(85)
        layout.addWidget(self.result)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept_field)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.parameters()
        self.refresh_steps()

    def parameters(self, *_):
        op = self.operation.currentData()
        self.a.clear()
        self.b.clear()
        self.a.setEnabled(op in ("remove","replace","split","prefix","suffix"))
        self.b.setEnabled(op in ("replace","split"))
        self.a.setPlaceholderText("Separator (blank = whitespace)" if op == "split" else "Text")
        self.b.setPlaceholderText("Index, e.g. 0 or -1" if op == "split" else "Replacement")

    def validated(self, steps):
        return validate_field(self.name.text(), self.selector.text(), self.attribute.text(), self.as_url.isChecked(), steps)

    def refresh_steps(self):
        self.table.setRowCount(len(self.steps))
        for i, step in enumerate(self.steps):
            for j, key in enumerate(("op","a","b")):
                self.table.setItem(i,j,QTableWidgetItem(step.get(key,"")))
        self.result.clear()

    def add_step(self):
        try:
            step = {"op":self.operation.currentData(),"a":self.a.text() if self.a.isEnabled() else "", "b":self.b.text() if self.b.isEnabled() else ""}
            candidate = self.steps + [step]
            self.validated(candidate)
            self.steps = candidate
            self.refresh_steps()
            self.message.clear()
        except Exception as exc:
            self.message.setText(str(exc))

    def remove_step(self):
        i = self.table.currentRow()
        if 0 <= i < len(self.steps):
            del self.steps[i]
            self.refresh_steps()

    def move(self, delta):
        i = self.table.currentRow()
        j = i + delta
        if 0 <= i < len(self.steps) and 0 <= j < len(self.steps):
            self.steps[i], self.steps[j] = self.steps[j], self.steps[i]
            self.refresh_steps()
            self.table.selectRow(j)

    def preview(self):
        try:
            self.validated(self.steps)
            self.result.setPlainText(apply_transformations(self.sample.toPlainText().strip(), self.steps))
            self.message.clear()
        except Exception as exc:
            self.message.setText(str(exc))

    def accept_field(self):
        try:
            self.field = self.validated(self.steps)
            self.accept()
        except Exception as exc:
            self.message.setText(str(exc))
