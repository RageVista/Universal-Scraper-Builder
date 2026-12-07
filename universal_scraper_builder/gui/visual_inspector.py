"""Interactive browser inspector; selector assignment is explicit."""
import json
import logging

LOG = logging.getLogger(__name__)

from PySide6.QtCore import QUrl, QTimer, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QComboBox, QPlainTextEdit, QSplitter, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QCheckBox,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

from universal_scraper_builder.core.fetch import validate_url
from universal_scraper_builder.core.models import ROLES

# Run in an isolated JavaScript world, without exposing Python objects to pages.
WORLD = 1
INSTALL = r"""
(() => {
    if (window.__usbInspector) return;
    const state = window.__usbInspector = {active:false, result:null, marks:[]};
    const clear = () => {
        for (const [el, value, priority] of state.marks) {
            if (value) el.style.setProperty('outline', value, priority);
            else el.style.removeProperty('outline');
        }
        state.marks = [];
    };
    state.clear = clear;
    state.select = (selector) => {
        clear();
        try {
            const matches = document.querySelectorAll(selector);
            for (const el of Array.from(matches).slice(0, 500)) {
                state.marks.push([el, el.style.getPropertyValue('outline'),
                    el.style.getPropertyPriority('outline')]);
                el.style.setProperty('outline', '2px solid #1685ff', 'important');
            }
            return {count:matches.length, error:''};
        } catch (e) { return {count:0, error:String(e)}; }
    };
    const simple = el => el.localName + Array.from(el.classList).slice(0,3)
        .map(c => '.' + CSS.escape(c)).join('');
    const unique = el => {
        const parts = [];
        for (let node = el; node; node = node.parentElement) {
            if (node.id) {
                const id = '#' + CSS.escape(node.id);
                if (document.querySelectorAll(id).length === 1) {
                    parts.unshift(id);
                    break;
                }
            }
            let part = simple(node);
            if (node.parentElement) {
                const siblings = Array.from(node.parentElement.children);
                part += ':nth-child(' + (siblings.indexOf(node)+1) + ')';
            }
            parts.unshift(part);
        }
        return parts.join(' > ');
    };
    state.mode = 'repeating';
    state.current = null;
    state.serial = 0;
    state.inspect = el => {
        if (!el || !el.isConnected) return;
        clear();
        state.current = el;
        const parent = el.parentElement;
        const repeating = el.classList.length || !parent ? simple(el) :
            simple(parent) + ' > ' + simple(el);
        let scoped = repeating;
        let anchor = parent;
        while (anchor && !anchor.classList.length && !anchor.id)
            anchor = anchor.parentElement;
        if (anchor && anchor !== document.body && anchor !== document.documentElement) {
            const parts = [];
            for (let node = el; node && node !== anchor; node = node.parentElement)
                parts.unshift(simple(node));
            scoped = (anchor.id ? '#' + CSS.escape(anchor.id) : simple(anchor)) +
                ' > ' + parts.join(' > ');
        }
        // Table values are identified by their row header where possible.
        // CSS :has is usable by both Chromium and SoupSieve; use a unique
        // header-row structural selector only when it actually matches el.
        let tableValue = '';
        let rowLabel = '';
        const cell = el.closest('td');
        if (cell && cell === el && cell.parentElement.localName === 'tr') {
            const row = cell.parentElement;
            const header = Array.from(row.children).find(c => c.localName === 'th');
            if (header) {
                rowLabel = (header.innerText || header.textContent || '').trim();
                const table = row.closest('table');
                if (table) {
                    const index = Array.from(row.parentElement.children).indexOf(row) + 1;
                    const col = Array.from(row.children).indexOf(cell) + 1;
                    const candidate = simple(table) + ' tr:nth-child(' + index + ') > td:nth-child(' + col + ')';
                    const matches = document.querySelectorAll(candidate);
                    if (matches.length === 1 && matches[0] === el) tableValue = candidate;
                }
            }
        }
        const options = {repeating, scoped, unique:unique(el), table:tableValue || unique(el)};
        const selector = options[state.mode] || repeating;
        const attributes = Object.fromEntries(Array.from(el.attributes).map(a => [a.name,a.value]));
        const hierarchy = [];
        for (let node = el; node; node = node.parentElement) hierarchy.unshift(simple(node));
        const containers = [];
        for (let node = parent; node && node !== document.body && node !== document.documentElement; node = node.parentElement) {
            if (!node.parentElement || !['article','li','tr','div','section'].includes(node.localName)) continue;
            const candidate = simple(node);
            const peers = Array.from(node.parentElement.children).filter(el => el.matches(candidate));
            if (peers.length < 2) continue;
            const scopedContainer = simple(node.parentElement) + ' > ' + candidate;
            const count = document.querySelectorAll(scopedContainer).length;
            if (count >= 2 && count <= 1000) containers.push({selector:scopedContainer,count});
        }
        const result = state.select(selector);
        state.result = JSON.stringify({serial:++state.serial, tag:el.localName, selector, attributes,
            hierarchy:hierarchy.join(' > '), text:(el.innerText || el.textContent || '').trim().slice(0,4000),
            count:result.count, containers, rowLabel, tableValue});
    };
    state.move = direction => {
        const el = state.current;
        if (!el || !el.isConnected) return;
        const next = {parent:el.parentElement, child:el.firstElementChild,
            previous:el.previousElementSibling, next:el.nextElementSibling}[direction];
        if (next) {
            state.inspect(next);
            next.scrollIntoView({block:'nearest',inline:'nearest'});
        }
    };
    document.addEventListener('click', event => {
        if (!state.active || !(event.target instanceof Element)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        state.inspect(event.target);
    }, true);
})();
"""


class VisualInspector(QWidget):
    assigned = Signal(str, str, str)
    message = Signal(str)
    container_assigned = Signal(str)

    def __init__(self, url_provider, parent=None, *, custom_fields=False, external_panel=False):
        super().__init__(parent)
        self.url_provider = url_provider
        self.custom_fields = custom_fields
        self.active = False
        self.pending = False
        self.generation = 0
        self.last_result = None
        self.selected_data = {}
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        self.load_button = QPushButton("Load Website")
        self.load_button.clicked.connect(self.load)
        toolbar.addWidget(self.load_button)
        self.inspect_button = QPushButton("Inspect Elements")
        self.inspect_button.setCheckable(True)
        self.inspect_button.setEnabled(False)
        self.inspect_button.toggled.connect(self.toggle)
        toolbar.addWidget(self.inspect_button)
        stop = QPushButton("Stop Browser")
        stop.clicked.connect(self.stop)
        toolbar.addWidget(stop)
        for label, callback in [("Back", lambda: self.browser.back()), ("Forward", lambda: self.browser.forward()), ("Refresh", lambda: self.browser.reload())]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        toolbar.addStretch()
        self.address = QLineEdit()
        self.address.setPlaceholderText("Browser address")
        self.address.returnPressed.connect(self.go)
        toolbar.addWidget(self.address, 2)
        go = QPushButton("Go")
        go.clicked.connect(self.go)
        toolbar.addWidget(go)
        layout.addLayout(toolbar)
        split = QSplitter()
        self.browser = QWebEngineView()
        self.browser.urlChanged.connect(lambda url: self.address.setText(url.toString()))
        self.browser.loadStarted.connect(self.started)
        self.browser.loadFinished.connect(self.loaded)
        self.browser.loadProgress.connect(self.loading_progress)
        self.browser.page().renderProcessTerminated.connect(self.renderer_terminated)
        split.addWidget(self.browser)
        panel = self.inspector_panel = QWidget()
        form = QVBoxLayout(panel)
        self.status = QLabel("Load a website, enable inspection, then click an element.")
        self.status.setWordWrap(True)
        form.addWidget(self.status)
        navigation = QHBoxLayout()
        for label, direction in [("Parent", "parent"), ("Child", "child"), ("Previous", "previous"), ("Next", "next")]:
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, d=direction: self.move_element(d))
            navigation.addWidget(button)
        form.addLayout(navigation)
        self.hierarchy = QLabel("Hierarchy: —")
        self.hierarchy.setWordWrap(True)
        form.addWidget(self.hierarchy)
        self.selector_mode = QComboBox()
        self.selector_mode.addItem("Repeating elements", "repeating")
        self.selector_mode.addItem("Container-specific", "scoped")
        self.selector_mode.addItem("Unique element", "unique")
        if custom_fields:
            self.selector_mode.addItem("Table value (specific row)", "table")
        self.selector_mode.currentIndexChanged.connect(self.change_mode)
        form.addWidget(self.selector_mode)
        form.addWidget(QLabel("CSS selector (editable)"))
        self.selector = QLineEdit()
        form.addWidget(self.selector)
        highlight = QPushButton("Highlight Matches")
        highlight.clicked.connect(self.highlight)
        form.addWidget(highlight)
        container_button = QPushButton("Use as Record Container")
        container_button.clicked.connect(self.assign_container)
        form.addWidget(container_button)
        container_button.setVisible(not custom_fields)
        self.tag_label = QLabel("HTML tag: —")
        form.addWidget(self.tag_label)
        self.count_label = QLabel("Matches: —")
        form.addWidget(self.count_label)
        form.addWidget(QLabel("Available attributes (click to select)"))
        self.details = QTableWidget(0, 2)
        self.details.setHorizontalHeaderLabels(["Attribute", "Value"])
        self.details.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.details.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.details.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.details.cellClicked.connect(self.choose_attribute)
        form.addWidget(self.details, 1)
        form.addWidget(QLabel("Extract attribute"))
        self.attribute = QComboBox()
        self.attribute.setEditable(True)
        self.attribute.addItems(["text"] if self.custom_fields else ["auto", "text"])
        form.addWidget(self.attribute)
        form.addWidget(QLabel("Selected element value"))
        self.value = QPlainTextEdit()
        self.value.setReadOnly(True)
        self.value.setMaximumHeight(85)
        form.addWidget(self.value)
        self.attribute.currentTextChanged.connect(self.update_value)
        self.role = QComboBox()
        if custom_fields:
            self.role.hide()
            self.field_name = QLineEdit()
            self.field_name.setPlaceholderText("e.g. product_name")
            self.field_name.setClearButtonEnabled(True)
            self.resolve_urls = QCheckBox("Resolve relative URLs")
            form.addWidget(QLabel("New field name"))
            form.addWidget(self.field_name)
            form.addWidget(self.resolve_urls)
            self.field_name.returnPressed.connect(self.assign)
            self.attribute.currentTextChanged.connect(
                lambda attr: self.resolve_urls.setChecked(attr in ("href", "src", "data-src", "data-url", "data-original", "data-full")))
        else:
            form.addWidget(QLabel("Assign to field"))
            self.role.addItems(ROLES)
            form.addWidget(self.role)
        self.assign_button = QPushButton("Add Field" if custom_fields else "Assign Selector")
        self.assign_button.clicked.connect(self.assign)
        self.assign_button.setEnabled(not custom_fields)
        form.addWidget(self.assign_button)
        if not external_panel:
            split.addWidget(panel)
            split.setSizes([850, 400])
        else:
            panel.hide()
            self.load_button.hide()
            self.address.hide()
            go.hide()
        layout.addWidget(split, 1)
        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.poll)
        self.load_watchdog = QTimer(self)
        self.load_watchdog.setSingleShot(True)
        self.load_watchdog.setInterval(30000)
        self.load_watchdog.timeout.connect(self.loading_timeout)

    def js(self, source, callback=None):
        if callback is None:
            self.browser.page().runJavaScript(source, WORLD)
        else:
            self.browser.page().runJavaScript(source, WORLD, callback)

    def load(self):
        try:
            url = validate_url(self.url_provider())
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.navigate(url)

    def go(self):
        try:
            self.navigate(validate_url(self.address.text()))
        except ValueError as exc:
            self.status.setText(str(exc))

    def navigate(self, url):
        LOG.info("Visual inspector: calling setUrl")
        self.status.setText("Starting browser navigation...")
        self.load_watchdog.start()
        self.browser.setUrl(QUrl(url))
        LOG.info("Visual inspector: setUrl returned")

    def loading_progress(self, percent):
        self.status.setText(f"Loading website... {percent}%")
        if percent in (0, 100):
            LOG.info("Visual inspector: browser progress %d%%", percent)

    def loading_timeout(self):
        LOG.warning("Visual inspector: load has not completed after 30 seconds")
        self.status.setText("Browser load is taking longer than expected. Use Stop Browser if needed.")

    def renderer_terminated(self, status, code):
        self.load_watchdog.stop()
        self.timer.stop()
        self.generation += 1
        self.pending = False
        self.active = False
        self.inspect_button.blockSignals(True)
        self.inspect_button.setChecked(False)
        self.inspect_button.blockSignals(False)
        self.inspect_button.setEnabled(False)
        if self.custom_fields:
            self.assign_button.setEnabled(False)
        self.status.setText(f"Browser renderer exited ({code}). Reload to retry.")
        LOG.error("Visual inspector: renderer terminated: %s, exit code %s", status, code)

    def move_element(self, direction):
        if self.active:
            self.js("window.__usbInspector && window.__usbInspector.move(" + json.dumps(direction) + ")")

    def change_mode(self, *_args):
        mode = self.selector_mode.currentData()
        self.js("if(window.__usbInspector){window.__usbInspector.mode=" + json.dumps(mode) + ";if(window.__usbInspector.active)window.__usbInspector.inspect(window.__usbInspector.current);}")

    def started(self):
        LOG.info('Visual inspector: loadStarted')
        self.load_watchdog.start()
        self.generation += 1
        self.timer.stop()
        self.pending = False
        self.inspect_button.setChecked(False)
        self.inspect_button.setEnabled(False)
        self.selector.clear()
        self.details.setRowCount(0)
        self.selected_data = {}
        if self.custom_fields:
            self.assign_button.setEnabled(False)
            self.field_name.clear()
        self.attribute.clear()
        self.attribute.addItems(["text"] if self.custom_fields else ["auto", "text"])
        self.value.clear()
        self.hierarchy.setText("Hierarchy: —")
        self.tag_label.setText("HTML tag: —")
        self.count_label.setText("Matches: —")
        self.last_result = None
        self.status.setText("Loading website...")

    def loaded(self, ok):
        self.load_watchdog.stop()
        LOG.info('Visual inspector: loadFinished=%s', ok)
        if not ok:
            self.status.setText("Website loading failed or stopped.")
            self.message.emit("Visual inspector: website loading failed or stopped")
            return
        self.js(INSTALL)
        self.change_mode()
        self.inspect_button.setEnabled(True)
        self.status.setText("Website loaded. Enable Inspect Elements.")
        self.message.emit("Visual inspector: loaded " + self.browser.url().toString())

    def toggle(self, enabled):
        self.active = enabled
        self.js("if(window.__usbInspector){window.__usbInspector.active="
                + ("true" if enabled else "false")
                + ";if(!window.__usbInspector.active)window.__usbInspector.clear();}")
        if enabled:
            self.timer.start()
        else:
            self.timer.stop()

    def stop(self):
        self.load_watchdog.stop()
        LOG.info('Visual inspector: stop requested')
        self.inspect_button.setChecked(False)
        self.browser.stop()

    def poll(self):
        if self.pending or not self.active:
            return
        self.pending = True
        generation = self.generation
        self.js("window.__usbInspector ? window.__usbInspector.result : null",
                lambda result: self.receive(result, generation))

    def receive(self, raw, generation):
        if generation != self.generation:
            return
        self.pending = False
        if not self.active or not raw or raw == self.last_result:
            return
        try:
            result = json.loads(raw)
        except (TypeError, ValueError):
            return
        self.last_result = raw
        self.selector.setText(result["selector"])
        previous_attribute = self.attribute.currentText() if self.selected_data.get("hierarchy") == result.get("hierarchy") else ("text" if self.custom_fields else "auto")
        self.selected_data = result
        if self.custom_fields and result.get("tableValue") and self.selector_mode.currentData() == "repeating":
            self.selector_mode.setCurrentIndex(self.selector_mode.findData("table"))
            self.assign_button.setEnabled(False)
            return
        self.hierarchy.setText(result.get("hierarchy", ""))
        self.tag_label.setText("HTML tag: " + result["tag"])
        self.count_label.setText("Matches: " + str(result["count"]))
        rows = [("text", result["text"])] + list(result["attributes"].items())
        self.details.setRowCount(len(rows))
        self.attribute.clear()
        self.attribute.addItems(([] if self.custom_fields else ["auto"]) + [name for name, _ in rows])
        for i, (name, value) in enumerate(rows):
            self.details.setItem(i, 0, QTableWidgetItem(name))
            self.details.setItem(i, 1, QTableWidgetItem(value))
        self.attribute.setCurrentText(previous_attribute if self.attribute.findText(previous_attribute) >= 0 else ("text" if self.custom_fields else "auto"))
        self.update_value()
        if self.custom_fields:
            self.assign_button.setEnabled(True)
        self.status.setText(f'{result["count"]} matching elements' + (f" — table row: {result.get(\'rowLabel\')}" if self.custom_fields and result.get("rowLabel") else ""))

    def choose_attribute(self, row, _column):
        self.attribute.setCurrentText(self.details.item(row, 0).text())

    def update_value(self, *_args):
        name = self.attribute.currentText()
        value = self.selected_data.get("text", "") if name == "text" else self.selected_data.get("attributes", {}).get(name, "")
        self.value.setPlainText(value if name != "auto" else "Automatic extraction depends on assigned field.")

    def highlight(self):
        selector = self.selector.text().strip()
        if not selector:
            return
        self.js("window.__usbInspector ? JSON.stringify(window.__usbInspector.select("
                + json.dumps(selector) + ")) : null", self.highlight_result)

    def highlight_result(self, raw):
        if not raw:
            return
        result = json.loads(raw)
        self.count_label.setText("Matches: " + str(result["count"]))
        self.status.setText(result["error"] or f'{result["count"]} matching elements')

    def assign_container(self):
        selector = self.selector.text().strip()
        if selector:
            self.container_assigned.emit(selector)
            self.status.setText("Record container assigned. Test in Selector Builder.")

    def set_fields(self, fields):
        previous = self.role.currentText()
        self.role.clear()
        self.role.addItems(list(fields))
        if previous in fields:
            self.role.setCurrentText(previous)

    def assign(self):
        selector = self.selector.text().strip()
        if selector and self.role.currentText():
            self.assigned.emit(self.role.currentText(), selector, self.attribute.currentText().strip() or "auto")
            self.status.setText("Selector assigned. Test it in Selector Builder.")
