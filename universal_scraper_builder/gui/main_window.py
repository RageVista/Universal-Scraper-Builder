"""Main desktop application. Network and browser work is always off the GUI thread."""
import json
import logging
from pathlib import Path

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QPushButton, QComboBox, QTabWidget, QTextEdit, QLabel,
    QSplitter, QTreeWidget, QTreeWidgetItem, QTableWidget, QTableWidgetItem,
    QHeaderView, QSpinBox, QMessageBox, QFileDialog, QGroupBox,
)
from universal_scraper_builder.core.models import ROLES, SiteConfig
from universal_scraper_builder.core.analyzer import suggest, extract, html_tree
from universal_scraper_builder.core.fetch import validate_url
from universal_scraper_builder.core.generator import export_script
from universal_scraper_builder.core.storage import ConfigStore
from .workers import Worker
from .visual_inspector import VisualInspector

LOG = logging.getLogger(__name__)

class MainWindow(QMainWindow):
    def __init__(self, db_path: Path):
        super().__init__()
        self.setWindowTitle("Universal Scraper Builder — P2")
        self.resize(1320, 850)
        self.store = ConfigStore(db_path)
        self.current_page = None
        self.thread = None
        self.worker = None
        self._build()
        self.refresh_sites()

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
        top.addWidget(self._button("Load Saved", self.load_site))
        top.addWidget(self._button("Save Config", self.save_site))
        top.addWidget(self._button("Export .py", self.export))

        source = QHBoxLayout()
        outer.addLayout(source)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.com/profiles/")
        source.addWidget(QLabel("URL:"))
        source.addWidget(self.url, 1)
        self.mode = QComboBox()
        self.mode.addItems(["requests", "selenium"])
        source.addWidget(self.mode)
        source.addWidget(QLabel("Pages:"))
        self.pages = QSpinBox()
        self.pages.setRange(1, 100)
        self.pages.setValue(1)
        source.addWidget(self.pages)
        self.start_btn = self._button("Analyse URL", self.load_page)
        source.addWidget(self.start_btn)
        self.stop_btn = self._button("Stop", self.stop)
        self.stop_btn.setEnabled(False)
        source.addWidget(self.stop_btn)

        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        self._build_inspector()
        self._build_selectors()
        self._build_preview()
        self._build_logs()
        self.visual_inspector = VisualInspector(self.url.text, self)
        self.visual_inspector.assigned.connect(self.assign_visual_selector)
        self.visual_inspector.message.connect(self.log)
        self.tabs.addTab(self.visual_inspector, "Visual Inspector")
        self.status = QLabel("Ready — discovery only; image downloading is not implemented")
        outer.addWidget(self.status)

    def assign_visual_selector(self, role, selector, attribute):
        self.selectors[role].setText(selector)
        self.attributes[role].setCurrentText(attribute)
        self.log(f"Visual selector assigned: {role}: {selector}")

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
        self.tabs.addTab(page, "HTML Inspector")

    def _build_selectors(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        group = QGroupBox("Selectors (editable; CSS syntax)")
        form = QFormLayout(group)
        self.selectors = {}
        self.attributes = {}
        for role in ROLES:
            entry = QLineEdit()
            entry.setPlaceholderText(f"e.g. {('h1' if role == 'actress_name' else 'a.' + role.replace('_urls',''))}")
            self.selectors[role] = entry
            attribute = QComboBox()
            attribute.setEditable(True)
            attribute.addItems(["auto", "text", "title", "href", "src", "data-src", "data-full", "alt"])
            self.attributes[role] = attribute
            row = QHBoxLayout()
            row.addWidget(entry, 1)
            row.addWidget(attribute)
            form.addRow(role.replace("_", " ").title(), row)
        layout.addWidget(group)
        actions = QHBoxLayout()
        actions.addWidget(self._button("Suggest Selectors", self.make_suggestions))
        actions.addWidget(self._button("Test on Loaded HTML", self.test_local))
        layout.addLayout(actions)
        self.suggestion_table = QTableWidget(0, 5)
        self.suggestion_table.setHorizontalHeaderLabels(["Role", "CSS selector", "Score", "Matches", "Example"])
        self.suggestion_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.suggestion_table.cellDoubleClicked.connect(self.use_suggestion)
        layout.addWidget(QLabel("Double-click a suggested row to populate its selector:"))
        layout.addWidget(self.suggestion_table, 1)
        self.tabs.addTab(page, "Selector Builder")

    def _build_preview(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(self._button("Test Loaded Page", self.test_local))
        row.addWidget(self._button("Test Multi-page Live", self.preview_live))
        row.addStretch()
        layout.addLayout(row)
        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        layout.addWidget(self.preview_text)
        layout.addWidget(QLabel("Image URLs are discovered candidates (often thumbnails), not verified full-size files. No downloads occur."))
        self.tabs.addTab(page, "Extraction Preview")

    def _build_logs(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)
        self.tabs.addTab(page, "Activity / Errors")

    def log(self, msg):
        self.status.setText(msg)
        self.log_text.append(msg)
        LOG.info(msg)

    def current_config(self):
        return SiteConfig(name=self.site_name.text().strip(), start_url=validate_url(self.url.text()),
                          fetch_mode=self.mode.currentText(), max_pages=self.pages.value(),
                          selectors={k: {"selector": edit.text().strip(), "attribute": self.attributes[k].currentText().strip() or "auto"} for k, edit in self.selectors.items() if edit.text().strip()})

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
        for role, field in self.selectors.items():
            rule = config.selectors.get(role, "")
            field.setText(rule.get("selector", "") if isinstance(rule, dict) else rule)
            self.attributes[role].setCurrentText(rule.get("attribute", "auto") if isinstance(rule, dict) else "auto")
        self.log(f"Loaded {config.name}")

    def save_site(self):
        try:
            site = self.current_config()
            self.store.save(site)
            self.refresh_sites()
            self.site_list.setCurrentText(site.name)
            self.log(f"Saved configuration: {site.name}")
        except Exception as exc:
            self.error(str(exc))

    def export(self):
        try:
            site = self.current_config()
        except Exception as exc:
            self.error(str(exc))
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export scraper", f"{site.name or 'scraper'}.py", "Python (*.py)")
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

    def _start(self, task):
        if self.thread is not None:
            self.log("A task is already running")
            return
        try:
            config = self.current_config()
        except Exception as exc:
            self.error(str(exc))
            return
        self.worker = Worker(task, config.start_url, config.fetch_mode, config.selectors, config.max_pages)
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.log)
        self.worker.failed.connect(self.error)
        self.worker.page_ready.connect(self.receive_page)
        self.worker.preview_ready.connect(self.show_preview)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self._finished)
        self.thread.finished.connect(self.thread.deleteLater)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.thread.start()

    def _finished(self):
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

    def receive_page(self, page):
        self.current_page = page
        self.html_source.setPlainText(page.html[:2_000_000])
        self.dom.clear()
        parents = {}
        for depth, label, selector in html_tree(page.html):
            item = QTreeWidgetItem([label, selector])
            if depth and depth - 1 in parents:
                parents[depth - 1].addChild(item)
            else:
                self.dom.addTopLevelItem(item)
            parents[depth] = item
        self.log(f"Loaded {page.url} using {page.method}; {len(page.html):,} HTML chars")
        self.make_suggestions()
        self.tabs.setCurrentIndex(1)

    def inspect_node(self, item, _column):
        self.inspected.setText(item.text(1))

    def copy_selector(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.inspected.text())

    def make_suggestions(self):
        if self.current_page is None:
            self.log("Analyse a URL first")
            return
        rows = suggest(self.current_page.html, self.current_page.url)
        self.suggestion_table.setRowCount(len(rows))
        for i, s in enumerate(rows):
            for j, value in enumerate((s.role, s.selector, str(s.score), str(s.matches), s.example)):
                self.suggestion_table.setItem(i, j, QTableWidgetItem(value))
        self.log(f"Generated {len(rows)} suggestions; double-click to apply")

    def use_suggestion(self, row, _column):
        role = self.suggestion_table.item(row, 0).text()
        selector = self.suggestion_table.item(row, 1).text()
        self.selectors[role].setText(selector)
        self.attributes[role].setCurrentText("auto")
        self.log(f"Selected {role}: {selector}")

    def test_local(self):
        if self.current_page is None:
            self.log("Analyse a URL first")
            return
        try:
            config = self.current_config()
            values, errors = extract(self.current_page.html, self.current_page.url, config.selectors)
            self.show_preview([{"url": self.current_page.url, "data": values, "errors": errors}])
        except Exception as exc:
            self.error(str(exc))

    def show_preview(self, results):
        self.preview_text.setPlainText(json.dumps(results, indent=2, ensure_ascii=False))
        self.tabs.setCurrentIndex(2)
        self.log(f"Preview: {len(results)} page(s)")

    def error(self, msg):
        self.log("ERROR: " + msg)
        QMessageBox.warning(self, "Scraper Builder", msg)

    def closeEvent(self, event):
        if self.thread is not None:
            self.stop()
            QMessageBox.information(self, "Task running", "A background task is still finishing. Close the app after it stops.")
            event.ignore()
            return
        event.accept()
