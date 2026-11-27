"""Interactive browser navigation test bench; independent of saved workflows."""
from threading import Event
from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QWidget, QVBoxLayout, QFormLayout, QLineEdit, QSpinBox, QPushButton, QHBoxLayout, QLabel, QPlainTextEdit
from universal_scraper_builder.core.navigation import navigate_pages

class NavigationWorker(QObject):
    message = Signal(str)
    page = Signal(object)
    finished = Signal()
    def __init__(self, url, selector, limit, marker, timeout):
        super().__init__()
        self.args = (url, selector, limit, marker, timeout)
        self.cancel = Event()
    @Slot()
    def run(self):
        try:
            for page in navigate_pages(*self.args, cancel=self.cancel, progress=self.message.emit):
                self.page.emit(page)
            self.message.emit("Stopped" if self.cancel.is_set() else "Finished")
        except InterruptedError:
            self.message.emit("Stopped")
        except Exception as exc:
            self.message.emit(f"Error: {type(exc).__name__}: {exc}")
        finally:
            self.finished.emit()

class NavigationTab(QWidget):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.thread = None
        self.worker = None
        self.snapshots = []
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Test browser clicks and next-page navigation in one Chrome session. Uses the URL at the top of the application."))
        form = QFormLayout()
        self.selector = QLineEdit("li.next a")
        self.marker = QLineEdit()
        self.marker.setPlaceholderText("Optional CSS selector for changing content")
        self.limit = QSpinBox()
        self.limit.setRange(1,100)
        self.limit.setValue(3)
        self.timeout = QSpinBox()
        self.timeout.setRange(1,60)
        self.timeout.setValue(15)
        for label, widget in [("Click CSS selector",self.selector),("Content change marker",self.marker),("Maximum pages (including first)",self.limit),("Wait timeout (seconds)",self.timeout)]:
            form.addRow(label,widget)
        layout.addLayout(form)
        bar = QHBoxLayout()
        self.once = QPushButton("Test Single Click")
        self.run = QPushButton("Test Next-page Navigation")
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.once.clicked.connect(lambda: self.start(2))
        self.run.clicked.connect(lambda: self.start(self.limit.value()))
        self.stop_btn.clicked.connect(self.stop)
        for button in (self.once,self.run,self.stop_btn):
            bar.addWidget(button)
        layout.addLayout(bar)
        self.activity = QPlainTextEdit()
        self.activity.setReadOnly(True)
        layout.addWidget(self.activity,1)
        self.html = QPlainTextEdit()
        self.html.setReadOnly(True)
        layout.addWidget(QLabel("Last captured HTML"))
        layout.addWidget(self.html,2)
    def start(self, limit):
        if self.thread is not None or self.main.thread is not None or self.main.workflow_builder.thread is not None:
            self.activity.appendPlainText("Another task is running.")
            return
        self.snapshots.clear()
        self.activity.clear()
        self.html.clear()
        self.worker = NavigationWorker(self.main.url.text(), self.selector.text(), limit, self.marker.text(), self.timeout.value())
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.message.connect(self.activity.appendPlainText)
        self.worker.page.connect(self.capture)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.done)
        self.thread.finished.connect(self.thread.deleteLater)
        self.once.setEnabled(False)
        self.run.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.thread.start()
    @Slot(object)
    def capture(self,page):
        self.snapshots.append(page)
        self.html.setPlainText(page.html)
        self.activity.appendPlainText(f"Captured {len(self.snapshots)} page(s): {page.url}")
    def stop(self):
        if self.worker is not None:
            self.worker.cancel.set()
    @Slot()
    def done(self):
        self.worker = None
        self.thread = None
        self.once.setEnabled(True)
        self.run.setEnabled(True)
        self.stop_btn.setEnabled(False)
