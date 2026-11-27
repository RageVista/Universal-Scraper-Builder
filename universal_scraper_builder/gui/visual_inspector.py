"""Interactive browser inspector; selector assignment is explicit."""
import json

from PySide6.QtCore import QUrl, QTimer, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QComboBox, QPlainTextEdit, QSplitter,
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
    document.addEventListener('click', event => {
        if (!state.active) return;
        const el = event.target;
        if (!(el instanceof Element)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        const tag = el.localName;
        const classes = Array.from(el.classList).slice(0, 3);
        let selector = tag + classes.map(c => '.' + CSS.escape(c)).join('');
        if (!classes.length && el.parentElement) {
            const parent = el.parentElement;
            const pc = Array.from(parent.classList).slice(0, 2);
            selector = parent.localName + pc.map(c => '.' + CSS.escape(c)).join('') + ' > ' + tag;
        }
        const attributes = Object.fromEntries(Array.from(el.attributes).map(a => [a.name,a.value]));
        const result = state.select(selector);
        state.result = JSON.stringify({tag, selector, attributes,
            text:(el.innerText || el.textContent || '').trim().slice(0, 4000),
            count:result.count});
    }, true);
})();
"""


class VisualInspector(QWidget):
    assigned = Signal(str, str)
    message = Signal(str)

    def __init__(self, url_provider, parent=None):
        super().__init__(parent)
        self.url_provider = url_provider
        self.active = False
        self.pending = False
        self.generation = 0
        self.last_result = None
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
        toolbar.addStretch()
        layout.addLayout(toolbar)
        split = QSplitter()
        self.browser = QWebEngineView()
        self.browser.loadStarted.connect(self.started)
        self.browser.loadFinished.connect(self.loaded)
        split.addWidget(self.browser)
        panel = QWidget()
        form = QVBoxLayout(panel)
        self.status = QLabel("Load a website, enable inspection, then click an element.")
        self.status.setWordWrap(True)
        form.addWidget(self.status)
        form.addWidget(QLabel("CSS selector (editable)"))
        self.selector = QLineEdit()
        form.addWidget(self.selector)
        highlight = QPushButton("Highlight Matches")
        highlight.clicked.connect(self.highlight)
        form.addWidget(highlight)
        form.addWidget(QLabel("Selected element attributes and text"))
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        form.addWidget(self.details, 1)
        self.role = QComboBox()
        self.role.addItems(ROLES)
        form.addWidget(self.role)
        assign = QPushButton("Assign Selector")
        assign.clicked.connect(self.assign)
        form.addWidget(assign)
        split.addWidget(panel)
        split.setSizes([850, 400])
        layout.addWidget(split, 1)
        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.poll)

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
        self.browser.setUrl(QUrl(url))

    def started(self):
        self.generation += 1
        self.timer.stop()
        self.pending = False
        self.inspect_button.setChecked(False)
        self.inspect_button.setEnabled(False)
        self.selector.clear()
        self.details.clear()
        self.last_result = None
        self.status.setText("Loading website...")

    def loaded(self, ok):
        if not ok:
            self.status.setText("Website loading failed or stopped.")
            self.message.emit("Visual inspector: website loading failed or stopped")
            return
        self.js(INSTALL)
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
        self.details.setPlainText(json.dumps(result, indent=2, ensure_ascii=False))
        self.status.setText(f'{result["count"]} matching elements')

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
        self.status.setText(result["error"] or f'{result["count"]} matching elements')

    def assign(self):
        selector = self.selector.text().strip()
        if selector:
            self.assigned.emit(self.role.currentText(), selector)
            self.status.setText("Selector assigned. Test it in Selector Builder.")
