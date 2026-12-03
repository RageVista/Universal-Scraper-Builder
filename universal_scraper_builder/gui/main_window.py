"""Main desktop application. Network and browser work is always off the GUI thread."""
import json
import logging
from time import perf_counter
from ..core.performance import elapsed_ms, preview_refresh_due
from .batch_updates import batch_updates
from pathlib import Path
from ..version import window_title

from PySide6.QtCore import Qt, QThread, QUrl, QObject, QEvent, QByteArray
from dataclasses import replace
from ..core.preferences import load_preferences, save_preferences, export_path
from .settings_tab import SettingsTab
from .history_tab import HistoryTab
from ..core.history import HistoryStore,domain_only
from .tables_tab import TableLayouts
from .appearance_style import AppearanceController
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QPushButton, QComboBox, QTabWidget, QTextEdit, QLabel,
    QSplitter, QTreeWidget, QTreeWidgetItem, QTableWidget, QTableWidgetItem,
    QHeaderView, QSpinBox, QMessageBox, QFileDialog, QGroupBox, QInputDialog, QAbstractItemView, QApplication, QMenu,
)
from universal_scraper_builder.core.models import ROLES, SiteConfig, resolve_preset
from universal_scraper_builder.core.analyzer import suggest, extract, html_tree, page_result, suggest_containers
from universal_scraper_builder.core.fetch import validate_url
from universal_scraper_builder.core.generator import export_script
from universal_scraper_builder.core.storage import ConfigStore
from universal_scraper_builder.core.results import flatten_results, display_value, export_results
from .workers import Worker
from .visual_inspector import VisualInspector
from .following_process_tab import FollowingProcessTab
from .workflow_builder import WorkflowBuilder
from .transformation_dialog import TransformationDialog
from .validation_dialog import ValidationDialog
from .field_rules_dialog import FieldRulesDialog
from .workflow_results import WorkflowResults
from .navigation_tab import NavigationTab
from .website_analysis_tab import WebsiteAnalysisTab
from .diagnostics_tab import DiagnosticsTab
from .integration_tab import IntegrationTab

LOG = logging.getLogger(__name__)

class ComboWheelGuard(QObject):
    """Do not change closed dropdowns by scrolling over them."""
    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Wheel and isinstance(watched, QComboBox) and not watched.view().isVisible():
            event.ignore()
            return True
        return super().eventFilter(watched, event)

class MainWindow(QMainWindow):
    def __init__(self, db_path: Path):
        super().__init__()
        self.setWindowTitle(window_title())
        self.resize(1320, 850)
        self.db_path = Path(db_path).resolve()
        self.preferences_path = self.db_path.with_name('preferences.json')
        self.preferences, self.preferences_warning = load_preferences(self.preferences_path)
        self.store = ConfigStore(db_path)
        self.current_page = None
        self.active_preset = "ImageScraper"
        self.last_results = []
        self.pending_preview = None
        self.preview_rendered_pages = 0
        self.preview_render_time = 0.0
        self.thread = None
        self.worker = None
        self.appearance = AppearanceController()
        self.appearance.apply(self.preferences)
        try:
            self.history_store = HistoryStore(self.db_path.with_name('history.sqlite3'))
        except Exception as exc:
            self.history_store = None
            LOG.warning('History unavailable: %s', exc)
        self._build()
        self.table_layouts = TableLayouts(self)
        self.settings.tables_tab.bind(self.table_layouts)
        self._wheel_guard = ComboWheelGuard(self)
        QApplication.instance().installEventFilter(self._wheel_guard)
        self.refresh_sites()
        if self.preferences.remember_window and self.preferences.geometry:
            self.restoreGeometry(QByteArray.fromHex(self.preferences.geometry.encode('ascii')))
        for index in range(self.tabs.count()):
            if self.tabs.tabText(index) == self.preferences.startup_tab:
                self.tabs.setCurrentIndex(index)
                break
        if self.preferences_warning:
            self.log(self.preferences_warning)

    def default_export_path(self, filename):
        return export_path(self.preferences, filename)

    def _button(self, label, callback):
        button = QPushButton(label)
        button.clicked.connect(callback)
        return button

    def _build(self):
        container = QWidget()
        self.setCentralWidget(container)
        outer = QVBoxLayout(container)
        top = QHBoxLayout()
        outer.addLayout(top)
        self.site_name = QLineEdit()
        self.site_name.setPlaceholderText("Site configuration name")
        top.addWidget(QLabel("Site:"))
        top.addWidget(self.site_name, 1)
        self.site_list = QComboBox()
        self.site_list.setMinimumWidth(160)
        top.addWidget(self.site_list)
        self.load_site_button = self._button("Load Saved", self.load_site)
        self.save_site_button = self._button("Save Config", self.save_site)
        top.addWidget(self.load_site_button)
        top.addWidget(self.save_site_button)
        top.addWidget(self._button("Export .py", self.export))

        source = QHBoxLayout()
        outer.addLayout(source)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.com/profiles/")
        source.addWidget(QLabel("URL:"))
        source.addWidget(self.url, 1)
        self.mode = QComboBox()
        self.mode.addItems(["requests", "selenium"])
        self.mode.setCurrentText(self.preferences.fetch_mode)
        source.addWidget(self.mode)
        source.addWidget(QLabel("Pages:"))
        self.pages = QSpinBox()
        self.pages.setRange(1, 100)
        self.pages.setValue(self.preferences.max_pages)
        source.addWidget(self.pages)
        self.start_btn = self._button("Analyse URL", self.load_page)
        source.addWidget(self.start_btn)
        self.stop_btn = self._button("Stop", self.stop)
        self.stop_btn.setEnabled(False)
        source.addWidget(self.stop_btn)

        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideNone)
        self.tabs.setMovable(False)
        outer.addWidget(self.tabs, 1)
        self._build_inspector()
        self._build_selectors()
        self._build_preview()
        self._build_logs()
        self.visual_inspector = VisualInspector(self.url.text, self)
        self.visual_inspector.assigned.connect(self.assign_visual_selector)
        self.visual_inspector.container_assigned.connect(self.set_record_container)
        self.visual_inspector.message.connect(self.log)
        self.tabs.addTab(self.visual_inspector, "Visual Inspector")
        self.sync_fields()
        self.workflow_builder = WorkflowBuilder(self)
        self.tabs.addTab(self.workflow_builder, "Workflow Builder")
        self.workflow_results = WorkflowResults(self)
        self.tabs.addTab(self.workflow_results, "Workflow Results")
        self.navigation = NavigationTab(self)
        self.tabs.addTab(self.navigation, "Browser Navigation")
        self.website_analysis = WebsiteAnalysisTab(self)
        self.tabs.addTab(self.website_analysis, "Automatic Website Analysis")
        self.diagnostics=DiagnosticsTab(self)
        self.tabs.addTab(self.diagnostics,"Diagnostics")
        self.integration = IntegrationTab(self)
        self.tabs.addTab(self.integration, "Integration / Export")
        self.settings = SettingsTab(self)
        self.tabs.addTab(self.settings, "Settings")
        self.history = HistoryTab(self)
        self.tabs.addTab(self.history, "History")
        self.following_process = FollowingProcessTab(self)
        self.tabs.addTab(self.following_process, "Website Following Process")
        tab_help = {"HTML Inspector":"Inspect HTML and candidate CSS selectors","Selector Builder":"Configure extraction fields and selectors","Extraction Preview":"Review extracted data","Activity / Errors":"Review activity and errors","Visual Inspector":"Select elements visually","Workflow Builder":"Configure and run multi-stage workflows","Workflow Results":"Review workflow results and relationships","Browser Navigation":"Configure browser navigation","Automatic Website Analysis":"Discover website structure and suggest workflows","Diagnostics":"Inspect snapshots and execution diagnostics","Integration / Export":"Map, validate and review data-only integration drafts"}
        for index in range(self.tabs.count()):
            label = self.tabs.tabText(index)
            self.tabs.setTabToolTip(index, tab_help.get(label, label))
        self.status = QLabel("Ready — discovery only; image downloading is not implemented")
        outer.addWidget(self.status)

    def assign_visual_selector(self, role, selector, attribute):
        for row in range(self.rules.rowCount()):
            if self.rules.item(row, 0).text().strip() == role:
                self.rules.item(row, 1).setText(selector)
                self.rules.cellWidget(row, 2).setCurrentText(attribute)
                if role not in ROLES and attribute in {"href", "src", "data-src", "data-full", "data-original", "data-url"}:
                    self.rules.cellWidget(row, 3).setCurrentText("url")
                self.log(f"Visual selector assigned: {role}: {selector}")
                return
        self.log("Add the field in Selector Builder first.")

    def _build_inspector(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Select an HTML node to inspect its candidate CSS selector. Suggestions are heuristics; test before saving."))
        split = QSplitter(Qt.Horizontal)
        self.dom = QTreeWidget()
        self.dom.setHeaderLabels(["HTML element", "Candidate CSS selector"])
        self.dom.setColumnWidth(0, 250)
        self.dom.itemClicked.connect(self.inspect_node)
        split.addWidget(self.dom)
        self.html_source = QTextEdit()
        self.html_source.setReadOnly(True)
        self.html_source.setPlaceholderText("HTML source appears after Analyse URL")
        split.addWidget(self.html_source)
        split.setSizes([650, 650])
        layout.addWidget(split, 1)
        self.inspected = QLineEdit()
        self.inspected.setReadOnly(True)
        layout.addWidget(self.inspected)
        layout.addWidget(self._button("Copy selected CSS selector to clipboard", self.copy_selector))
        self.inspector_page = page
        self.tabs.addTab(page, "HTML Inspector")

    def _build_selectors(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.stage_edit_bar = QWidget()
        edit_row = QHBoxLayout(self.stage_edit_bar)
        edit_row.setContentsMargins(0, 0, 0, 0)
        self.stage_edit_label = QLabel()
        edit_row.addWidget(self.stage_edit_label, 1)
        edit_row.addWidget(self._button("Save Stage Rules", lambda: self.workflow_builder.update_rules()))
        edit_row.addWidget(self._button("Cancel Editing", lambda: self.workflow_builder.cancel_edit()))
        layout.addWidget(self.stage_edit_bar)
        self.stage_edit_bar.hide()
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Extraction mode:"))
        self.extraction_mode = QComboBox()
        self.extraction_mode.addItems(["Single record per page", "Multiple records per page"])
        mode_row.addWidget(self.extraction_mode, 1)
        layout.addLayout(mode_row)
        preset_row = QHBoxLayout()
        self.preset = QComboBox()
        self.preset.addItems(["ImageScraper", "Custom Website", "Product Catalogue"])
        preset_row.addWidget(QLabel("Preset:"))
        preset_row.addWidget(self.preset)
        preset_row.addWidget(self._button("Apply Preset", self.apply_preset))
        preset_row.addStretch()
        preset_row.addWidget(self._button("Add Field", self.add_field))
        preset_row.addWidget(self._button("Delete Selected", self.delete_fields))
        layout.addLayout(preset_row)
        container_row = QHBoxLayout()
        container_row.addWidget(QLabel("Record Container:"))
        self.container = QLineEdit()
        self.container.setPlaceholderText("Optional: article.product_pod")
        container_row.addWidget(self.container, 1)
        self.suggest_container_btn = self._button("Suggest Containers", self.choose_container)
        self.test_container_btn = self._button("Test Container", self.test_container)
        container_row.addWidget(self.suggest_container_btn)
        container_row.addWidget(self.test_container_btn)
        layout.addLayout(container_row)
        self.container_status = QLabel()
        layout.addWidget(self.container_status)
        self.extraction_mode.currentIndexChanged.connect(self.sync_extraction_mode)
        self.sync_extraction_mode()
        layout.addWidget(QLabel("Edit field names and CSS selectors. Use next_page for pagination."))
        self.rules = QTableWidget(0, 7)
        self.rules.setHorizontalHeaderLabels(["Field name", "CSS selector", "Extract attribute", "Value type", "Transformations", "Fallbacks / Conditions", "Validation"])
        self.rules.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.rules.setColumnWidth(0, 180)
        self.rules.setColumnWidth(2, 150)
        self.rules.setColumnWidth(3, 110)
        self.rules.setColumnWidth(4, 125)
        self.rules.setColumnWidth(5, 155)
        self.rules.setMinimumHeight(220)
        self.rules.itemChanged.connect(self.sync_fields)
        layout.addWidget(self.rules, 1)
        self.set_rules({role: "" for role in ROLES})
        actions = QHBoxLayout()
        actions.addWidget(self._button("Suggest Selectors", self.make_suggestions))
        actions.addWidget(self._button("Test on Loaded HTML", self.test_local))
        layout.addLayout(actions)
        self.suggestion_table = QTableWidget(0, 6)
        self.suggestion_table.setHorizontalHeaderLabels(["Role", "CSS selector", "Score", "Matches", "Example", "Attribute"])
        self.suggestion_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.suggestion_table.cellDoubleClicked.connect(self.use_suggestion)
        layout.addWidget(QLabel("Double-click a suggested row to populate its selector:"))
        layout.addWidget(self.suggestion_table, 1)
        self.selector_page = page
        self.tabs.addTab(page, "Selector Builder")

    def sync_extraction_mode(self, *_args):
        multiple = self.extraction_mode.currentIndex() == 1
        for widget in (self.container, self.suggest_container_btn, self.test_container_btn):
            widget.setEnabled(multiple)
        self.container_status.setText("Define a repeating container; next_page is page-level." if multiple
                                      else "Single page: no record container. Preview shows independent field values.")

    def set_record_container(self, selector):
        self.container.setText(selector)
        self.extraction_mode.setCurrentIndex(1 if selector.strip() else 0)

    def set_stage_editing(self, name=None):
        self.stage_edit_label.setText("Currently editing: " + name if name else "")
        self.stage_edit_bar.setVisible(bool(name))
        self.load_site_button.setEnabled(not name)
        self.save_site_button.setEnabled(not name)

    def choose_container(self):
        if self.current_page is None:
            self.log("Analyse a URL first")
            return
        candidates = suggest_containers(self.current_page.html)
        if not candidates:
            self.container_status.setText("No repeating candidates found; use visual inspection.")
            return
        labels = [f"{selector} ({count} matches)" for selector, count in candidates]
        choice, ok = QInputDialog.getItem(self, "Record containers", "Candidate selector", labels, 0, False)
        if ok:
            self.container.setText(candidates[labels.index(choice)][0])
            self.test_container()

    def test_container(self):
        from bs4 import BeautifulSoup
        if self.current_page is None:
            self.log("Analyse a URL first")
            return
        try:
            count = len(BeautifulSoup(self.current_page.html, "html.parser").select(self.container.text().strip()))
            self.container_status.setText(f"{count} matching record containers")
        except Exception as exc:
            self.container_status.setText(str(exc))

    def append_rule(self, name, rule=""):
        row = self.rules.rowCount()
        self.rules.insertRow(row)
        self.rules.setItem(row, 0, QTableWidgetItem(name))
        selector = rule.get("selector", "") if isinstance(rule, dict) else rule
        self.rules.setItem(row, 1, QTableWidgetItem(selector))
        attribute = QComboBox()
        attribute.setEditable(True)
        attribute.addItems(["auto", "text", "title", "href", "src", "alt", "data-src", "data-full"])
        attribute.setCurrentText(rule.get("attribute", "auto") if isinstance(rule, dict) else "auto")
        self.rules.setCellWidget(row, 2, attribute)
        value_type = QComboBox()
        value_type.addItems(["auto", "text", "url"])
        value_type.setCurrentText(rule.get("value_type", "auto") if isinstance(rule, dict) else "auto")
        self.rules.setCellWidget(row, 3, value_type)
        from copy import deepcopy
        steps = deepcopy(rule.get("transformations", [])) if isinstance(rule, dict) else []
        button = QPushButton(f"Edit ({len(steps)})")
        button.steps = steps
        button.clicked.connect(lambda checked=False, b=button: self.edit_transformations(b))
        self.rules.setCellWidget(row, 4, button)
        extra = QPushButton()
        extra.fallbacks = deepcopy(rule.get("fallbacks", [])) if isinstance(rule, dict) else []
        extra.conditions = deepcopy(rule.get("conditions", [])) if isinstance(rule, dict) else []
        extra.setText(f"Edit ({len(extra.fallbacks)} / {len(extra.conditions)})")
        extra.clicked.connect(lambda checked=False, b=extra: self.edit_field_rules(b))
        self.rules.setCellWidget(row, 5, extra)
        validation = QPushButton()
        validation.rules = deepcopy(rule.get("validations", [])) if isinstance(rule, dict) else []
        validation.setText(f"Edit ({len(validation.rules)})")
        validation.clicked.connect(lambda checked=False, b=validation: self.edit_validation(b))
        self.rules.setCellWidget(row, 6, validation)

    def edit_validation(self, button):
        row = next((i for i in range(self.rules.rowCount()) if self.rules.cellWidget(i, 6) is button), None)
        if row is None:
            return
        dialog = ValidationDialog(self.rules.item(row, 0).text(), button.rules, self)
        if dialog.exec():
            button.rules = dialog.rules
            button.setText(f"Edit ({len(button.rules)})")

    def edit_field_rules(self, button):
        from copy import deepcopy
        row = next((i for i in range(self.rules.rowCount()) if self.rules.cellWidget(i, 5) is button), None)
        if row is None:
            return
        name = self.rules.item(row, 0).text()
        rule = {"selector": self.rules.item(row, 1).text().strip(),
                "attribute": self.rules.cellWidget(row, 2).currentText(),
                "value_type": self.rules.cellWidget(row, 3).currentText(),
                "transformations": deepcopy(self.rules.cellWidget(row, 4).steps),
                "fallbacks": deepcopy(button.fallbacks),
                "conditions": deepcopy(button.conditions)}
        container = self.container.text().strip() if self.extraction_mode.currentIndex() == 1 else ""
        dialog = FieldRulesDialog(name, rule, self.current_page, container, self)
        if dialog.exec():
            button.fallbacks = dialog.fallbacks
            button.conditions = dialog.conditions
            button.setText(f"Edit ({len(button.fallbacks)} / {len(button.conditions)})")

    def edit_transformations(self, button):
        from copy import deepcopy
        row = next((i for i in range(self.rules.rowCount()) if self.rules.cellWidget(i, 4) is button), None)
        if row is None:
            return
        name = self.rules.item(row, 0).text()
        sample = ""
        if self.current_page is not None:
            from universal_scraper_builder.core.analyzer import extract
            rule = {"selector": self.rules.item(row, 1).text(),
                    "attribute": self.rules.cellWidget(row, 2).currentText(),
                    "value_type": "text"}
            data, _ = extract(self.current_page.html, self.current_page.url, {name: rule})
            sample = next(iter(data.get(name, [])), "")
        dialog = TransformationDialog(name, deepcopy(button.steps), sample, self)
        if dialog.exec():
            button.steps = dialog.steps
            button.setText(f"Edit ({len(button.steps)})")

    def set_rules(self, rules):
        self.rules.blockSignals(True)
        try:
            self.rules.setRowCount(0)
            for name, rule in rules.items():
                self.append_rule(name, rule)
        finally:
            self.rules.blockSignals(False)
        self.sync_fields()

    def sync_fields(self, *_args):
        if hasattr(self, "visual_inspector"):
            names = []
            for row in range(self.rules.rowCount()):
                item = self.rules.item(row, 0)
                if item and item.text().strip() and item.text().strip() not in names:
                    names.append(item.text().strip())
            self.visual_inspector.set_fields(names)

    def add_field(self):
        names = {self.rules.item(row, 0).text().strip() for row in range(self.rules.rowCount())}
        index = 1
        while f"field_{index}" in names:
            index += 1
        self.append_rule(f"field_{index}", {"attribute": "text"})
        self.sync_fields()
        self.rules.setCurrentCell(self.rules.rowCount() - 1, 0)
        self.rules.editItem(self.rules.item(self.rules.rowCount() - 1, 0))

    def delete_fields(self):
        rows = sorted({index.row() for index in self.rules.selectedIndexes()}, reverse=True)
        for row in rows:
            self.rules.removeRow(row)
        self.sync_fields()

    def apply_preset(self):
        if self.rules.rowCount() and QMessageBox.question(
                self, "Replace rules", "Replace the current extraction rules with this preset?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            self.preset.setCurrentText(self.active_preset)
            return
        name = self.preset.currentText()
        self.active_preset = name
        if name == "ImageScraper":
            rules = {role: "" for role in ROLES}
        elif name == "Product Catalogue":
            rules = {key: {"attribute": attr, "value_type": kind}
                     for key, attr, kind in [
                         ("product_name", "text", "text"), ("product_url", "href", "url"),
                         ("price", "text", "text"), ("image_url", "src", "url"),
                         ("stock", "text", "text"), ("next_page", "href", "url")]}
        else:
            rules = {"name": {"attribute": "text"}, "next_page": {"attribute": "href", "value_type": "url"}}
        self.set_rules(rules)
        self.set_record_container("")

    def collect_rules(self):
        rules = {}
        for row in range(self.rules.rowCount()):
            name = self.rules.item(row, 0).text().strip()
            if not name or name in rules:
                raise ValueError("Field names must be non-empty and unique.")
            rules[name] = {
                "selector": self.rules.item(row, 1).text().strip(),
                "attribute": self.rules.cellWidget(row, 2).currentText().strip() or "auto",
                "value_type": self.rules.cellWidget(row, 3).currentText(),
            }
            from copy import deepcopy
            steps = self.rules.cellWidget(row, 4).steps
            if steps:
                rules[name]["transformations"] = deepcopy(steps)
            extra = self.rules.cellWidget(row, 5)
            if extra.fallbacks:
                rules[name]["fallbacks"] = deepcopy(extra.fallbacks)
            if extra.conditions:
                rules[name]["conditions"] = deepcopy(extra.conditions)
            if self.rules.cellWidget(row, 6).rules:
                rules[name]["validations"] = deepcopy(self.rules.cellWidget(row, 6).rules)
        return rules

    def _build_preview(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(self._button("Test Loaded Page", self.test_local))
        row.addWidget(self._button("Test Multi-page Live", self.preview_live))
        row.addStretch()
        row.addWidget(self._button("Export CSV", lambda: self.save_results("csv")))
        row.addWidget(self._button("Export JSON", lambda: self.save_results("json")))
        row.addWidget(self._button("Fit Columns", self.fit_preview_columns))
        layout.addLayout(row)
        self.preview_views = QTabWidget()
        self.preview_table = QTableWidget()
        self.preview_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.preview_table.verticalHeader().hide()
        self.preview_table.horizontalHeader().setSectionsMovable(True)
        self.preview_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.preview_table.customContextMenuRequested.connect(self.preview_menu)
        self.preview_views.addTab(self.preview_table, "Table View")
        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_views.addTab(self.preview_text, "JSON View")
        self.preview_summary = QTextEdit()
        self.preview_summary.setReadOnly(True)
        self.preview_views.addTab(self.preview_summary, "Summary")
        layout.addWidget(self.preview_views)
        layout.addWidget(QLabel("Image URLs are discovered candidates (often thumbnails), not verified full-size files. No downloads occur."))
        self.tabs.addTab(page, "Extraction Preview")

    def _build_logs(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.document().setMaximumBlockCount(2000)
        layout.addWidget(self.log_text)
        self.tabs.addTab(page, "Activity / Errors")

    def log(self, msg):
        self.status.setText(msg)
        self.log_text.append(msg)
        LOG.info(msg)

    def current_config(self):
        container = self.container.text().strip() if self.extraction_mode.currentIndex() == 1 else ""
        if self.extraction_mode.currentIndex() == 1 and not container:
            raise ValueError("Multiple records mode requires a Record Container selector.")
        return SiteConfig(name=self.site_name.text().strip(), start_url=validate_url(self.url.text()),
                          fetch_mode=self.mode.currentText(), max_pages=self.pages.value(),
                          selectors=self.collect_rules(), record_container=container, preset=self.active_preset)

    def refresh_sites(self):
        self.site_list.clear()
        for site_id, name in self.store.list_sites():
            self.site_list.addItem(name, site_id)

    def load_site(self):
        site_id = self.site_list.currentData()
        if site_id is None:
            return
        config = self.store.load(site_id)
        self.site_name.setText(config.name)
        self.url.setText(config.start_url)
        self.mode.setCurrentText(config.fetch_mode)
        self.pages.setValue(config.max_pages)
        rules = config.selectors
        if set(rules).issubset(ROLES) and not any(isinstance(rule, dict) and "value_type" in rule for rule in rules.values()):
            rules = {role: rules.get(role, "") for role in ROLES}
        self.active_preset = resolve_preset(config.preset, rules)
        self.preset.setCurrentText(self.active_preset)
        self.set_rules(rules)
        self.set_record_container(config.record_container)
        self.current_page = None
        self.dom.clear()
        self.html_source.clear()
        self.suggestion_table.setRowCount(0)
        self.container_status.setText("Analyse URL to test the loaded configuration.")
        self.log(f"Loaded {config.name}")
        self.history.record("Site",str(site_id),config.name,config.start_url,"Opened")

    def save_site(self):
        try:
            site = self.current_config()
            site_id = self.store.save(site)
            self.refresh_sites()
            self.site_list.setCurrentText(site.name)
            self.log(f"Saved configuration: {site.name}")
            self.history.record("Site",str(site_id),site.name,site.start_url,"Saved")
        except Exception as exc:
            self.error(str(exc))

    def export(self):
        try:
            site = self.current_config()
        except Exception as exc:
            self.error(str(exc))
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export scraper", self.default_export_path(f"{site.name or 'scraper'}.py"), "Python (*.py)")
        if path:
            try:
                export_script(site, path)
                self.log(f"Exported: {path}")
            except Exception as exc:
                self.error(str(exc))

    def load_page(self):
        self._start("load")

    def preview_live(self):
        self._start("preview")

    def approve_preview_python(self, selectors):
        from universal_scraper_builder.core.transformations import custom_sources, approve_custom_code
        codes = custom_sources(selectors)
        if not codes:
            return True
        if QMessageBox.warning(self, "Authorise custom Python", "Run only trusted code. It has your account permissions.\n\n" + "\n\n".join(codes), QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return False
        for code in codes:
            approve_custom_code(code)
        return True

    def _start(self, task):
        if self.website_analysis.thread is not None:
            self.log('Website analysis is running')
            return
        if self.navigation.thread is not None:
            self.log('Browser navigation is running')
            return
        if self.workflow_builder.thread is not None:
            self.log("A workflow is running")
            return
        if self.thread is not None:
            self.log("A task is already running")
            return
        try:
            config = self.current_config()
            if not self.approve_preview_python(config.selectors):
                return
        except Exception as exc:
            self.error(str(exc))
            return
        self.pending_preview = None
        self.preview_rendered_pages = 0
        self.preview_render_time = 0.0
        self.worker = Worker(task, config.start_url, config.fetch_mode, config.selectors, config.max_pages, config.record_container)
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.log)
        self.worker.failed.connect(self.error)
        self.worker.inspector_ready.connect(self.receive_inspector)
        self.worker.preview_ready.connect(self.queue_preview)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self._finished)
        self.thread.finished.connect(self.thread.deleteLater)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.thread.start()

    def _finished(self):
        self.flush_preview()
        self.thread = None
        self.worker = None
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.log("Task completed or stopped")

    def stop(self):
        if self.worker:
            self.worker.cancel()
            self.stop_btn.setEnabled(False)
            self.log("Stop requested; active HTTP/browser navigation may finish before cancellation")

    def receive_inspector(self, payload):
        page,nodes,rows,analysis_ms=payload
        started=perf_counter()
        if page is not None:
            self.current_page=page
            self.html_source.setPlainText(page.html[:2_000_000])
            with batch_updates(self.dom):
                self.dom.clear()
                parents={}
                for depth,label,selector in nodes:
                    item=QTreeWidgetItem([label,selector])
                    if depth and depth-1 in parents:
                        parents[depth-1].addChild(item)
                    else:
                        self.dom.addTopLevelItem(item)
                    parents[depth]=item
            self.log(f"Loaded {page.url} using {page.method}; {len(page.html):,} HTML chars")
            domain=domain_only(page.url)
            if domain:
                self.history.record("Website",domain,domain,page.url,"Analysed")
            self.tabs.setCurrentWidget(self.inspector_page)
        self.render_suggestions(rows)
        LOG.info("Performance: inspector analysis %.1f ms; GUI %.1f ms",analysis_ms,elapsed_ms(started))

    def inspect_node(self, item, _column):
        self.inspected.setText(item.text(1))

    def copy_selector(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.inspected.text())

    def render_suggestions(self, rows):
        with batch_updates(self.suggestion_table):
            self.suggestion_table.setRowCount(len(rows))
            for i,s in enumerate(rows):
                for j,value in enumerate((s.role,s.selector,str(s.score),str(s.matches),s.example,s.attribute)):
                    self.suggestion_table.setItem(i,j,QTableWidgetItem(value))
        self.log(f"Generated {len(rows)} suggestions; double-click to apply")

    def make_suggestions(self):
        if self.current_page is None:
            self.log("Analyse a URL first")
            return
        if any(x.thread is not None for x in (self,self.workflow_builder,self.navigation,self.website_analysis)):
            self.log("A task is already running")
            return
        try:
            rules=self.collect_rules()
        except ValueError as exc:
            self.log(str(exc))
            return
        self.worker=Worker("suggest",self.current_page.url,self.mode.currentText(),rules)
        self.worker.loaded_page=self.current_page
        self.thread=QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.inspector_ready.connect(self.receive_inspector)
        self.worker.failed.connect(self.error)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self._finished)
        self.thread.finished.connect(self.thread.deleteLater)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.log("Generating selector suggestions...")
        self.thread.start()

    def use_suggestion(self, row, _column):
        role = self.suggestion_table.item(row, 0).text()
        selector = self.suggestion_table.item(row, 1).text()
        self.assign_visual_selector(role, selector, self.suggestion_table.item(row, 5).text())

    def test_local(self):
        if self.current_page is None:
            self.log("Analyse a URL first")
            return
        try:
            config = self.current_config()
            if self.thread is not None or self.workflow_builder.thread is not None or self.navigation.thread is not None or self.website_analysis.thread is not None:
                self.log("A task is already running")
                return
            if not self.approve_preview_python(config.selectors):
                return
            self.pending_preview = None
            self.preview_rendered_pages = 0
            self.preview_render_time = 0.0
            self.worker = Worker("local", config.start_url, config.fetch_mode, config.selectors, config.max_pages, config.record_container)
            self.worker.loaded_page = self.current_page
            self.thread = QThread(self)
            self.worker.moveToThread(self.thread)
            self.thread.started.connect(self.worker.run)
            self.worker.preview_ready.connect(self.show_preview)
            self.worker.failed.connect(self.error)
            self.worker.finished.connect(self.thread.quit)
            self.worker.finished.connect(self.worker.deleteLater)
            self.thread.finished.connect(self._finished)
            self.thread.finished.connect(self.thread.deleteLater)
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
            self.thread.start()
        except Exception as exc:
            self.error(str(exc))

    def queue_preview(self,results):
        self.pending_preview=results
        if preview_refresh_due(len(results),self.preview_rendered_pages,perf_counter()-self.preview_render_time):
            self.flush_preview()

    def flush_preview(self):
        if self.pending_preview is not None:
            results=self.pending_preview
            self.pending_preview=None
            self.show_preview(results)
            self.preview_rendered_pages=len(results)
            self.preview_render_time=perf_counter()

    def show_preview(self, results):
        started=perf_counter()
        self.preview_text.setPlainText(json.dumps(results, indent=2, ensure_ascii=False))
        self.last_results = results
        grouped, fields, rows = flatten_results(results)
        if not grouped:
            fields = ["field", "value", "status"]
            rows = []
            for page in results:
                for key, values in page["data"].items():
                    error = page["errors"].get(key, "")
                    warning = page.get("diagnostics", {}).get(key, {}).get("warning", "")
                    status = error or warning or ("OK" if values else "Empty / no accepted value")
                    rows.append((page["url"], {"field":key, "value":values, "status":status}))
        with batch_updates(self.preview_table):
            self.preview_table.clear()
            self.preview_table.setColumnCount(len(fields) + 2)
            self.preview_table.setHorizontalHeaderLabels(["#", "Page URL"] + fields)
            self.preview_table.setRowCount(min(len(rows), 5000))
            for i, (url, record) in enumerate(rows[:5000]):
                values = [str(i + 1), url] + [
                    " | ".join(record.get(key, [])) if isinstance(record.get(key, []), list)
                    else str(record.get(key, "")) for key in fields]
                for j, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setToolTip(value)
                    self.preview_table.setItem(i, j, item)
            self.fit_preview_columns()
        lines = [f"Pages: {len(results)}", f"Records: {len(rows)}" if grouped else f"Independent values: {len(rows)}",
                 f"Errors: {sum(len(page['errors']) for page in results)}"]
        if grouped:
            lines += [f"{key}: {sum(bool(record.get(key)) for _, record in rows)} / {len(rows)} records populated" for key in fields]
        if len(rows) > 5000:
            lines.append("Table limited to 5000 rows; JSON contains all results.")
        for page in results:
            for field, error in page["errors"].items():
                lines.append(f"{field}: {error} ({page['url']})")
            for field, info in page.get("diagnostics", {}).items():
                if info.get("warning"):
                    lines.append(f"{field}: {info['warning']}")
        self.preview_summary.setPlainText("\n".join(lines))
        self.tabs.setCurrentWidget(self.selector_page)
        self.log(f"Preview: {len(results)} page(s)")
        LOG.info("Performance: preview GUI %.1f ms; %d displayed rows",elapsed_ms(started),min(len(rows),5000))

    def fit_preview_columns(self):
        header = self.preview_table.horizontalHeader()
        header.setResizeContentsPrecision(100)
        self.preview_table.resizeColumnsToContents()
        for column in range(self.preview_table.columnCount()):
            self.preview_table.setColumnWidth(column, min(420, max(45, self.preview_table.columnWidth(column))))

    def preview_menu(self, pos):
        item = self.preview_table.itemAt(pos)
        if item is None:
            return
        value = item.text()
        menu = QMenu(self)
        copy = menu.addAction("Copy value")
        urls = [v for v in value.split(" | ") if QUrl(v).scheme() in ("http", "https") and QUrl(v).host()]
        actions = {menu.addAction("Open URL" if len(urls) == 1 else "Open URL " + str(i+1)): url
                   for i, url in enumerate(urls[:20])}
        chosen = menu.exec(self.preview_table.viewport().mapToGlobal(pos))
        if chosen == copy:
            QApplication.clipboard().setText(value)
        elif chosen in actions:
            QDesktopServices.openUrl(QUrl(actions[chosen]))

    def save_results(self, kind):
        if not self.last_results:
            self.log("Run an extraction preview first")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export results", self.default_export_path("results." + kind),
                                             kind.upper() + " (*." + kind + ")")
        if path:
            try:
                export_results(self.last_results, path, kind)
                self.log("Exported results: " + path)
            except Exception as exc:
                self.error(str(exc))

    def error(self, msg):
        self.log("ERROR: " + msg)
        QMessageBox.warning(self, "Scraper Builder", msg)

    def closeEvent(self, event):
        if self.following_process.thread is not None:
            self.following_process.stop()
            event.ignore()
            return
        if self.website_analysis.thread is not None:
            self.website_analysis.stop()
            event.ignore()
            return
        if self.navigation.thread is not None:
            self.navigation.stop()
            event.ignore()
            return
        if self.workflow_builder.thread is not None:
            self.workflow_builder.stop()
            event.ignore()
            return
        if self.thread is not None:
            self.stop()
            QMessageBox.information(self, "Task running", "A background task is still finishing. Close the app after it stops.")
            event.ignore()
            return
        if not self.preferences_warning:
            try:
                save_preferences(self.preferences_path, replace(self.preferences, table_layouts=self.table_layouts.collect(), geometry=bytes(self.saveGeometry()).hex() if self.preferences.remember_window else ''))
            except (OSError, ValueError) as exc:
                LOG.warning('Could not save window geometry: %s', exc)
        event.accept()
