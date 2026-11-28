"""Interactive browser navigation test bench; independent of saved workflows."""
from threading import Event
from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QWidget, QVBoxLayout, QFormLayout, QLineEdit, QSpinBox, QPushButton, QHBoxLayout, QLabel, QPlainTextEdit
from universal_scraper_builder.core.navigation import navigate_pages, navigate_growth
from universal_scraper_builder.core.browser_actions import run_actions
from .action_builder import ActionBuilder
from PySide6.QtWidgets import QTabWidget, QCheckBox, QMessageBox
from pathlib import Path
from universal_scraper_builder.core.browser_sessions import BrowserSession, profile_path, clear_profile

class NavigationWorker(QObject):
    message = Signal(str)
    page = Signal(object)
    finished = Signal()
    waiting = Signal(bool)
    def __init__(self, url, selector, limit, marker, timeout, mode='next', idle_limit=2):
        super().__init__()
        self.args = (url, selector, limit, marker, timeout)
        self.cancel = Event()
        self.mode, self.idle_limit = mode, idle_limit
        self.action_steps = []
        self.variables = {}
        self.resume = Event()
        self.session_config = {}
    @Slot()
    def run(self):
        try:
            session = BrowserSession(**self.session_config, resume=self.resume, cancel=self.cancel, progress=self.message.emit, waiting=self.waiting.emit)
            if self.mode == 'actions':
                pages = run_actions(self.args[0], self.action_steps, self.variables, cancel=self.cancel, progress=self.message.emit, driver_factory=session.create)
            elif self.mode == 'next':
                pages = navigate_pages(*self.args, cancel=self.cancel, progress=self.message.emit, driver_factory=session.create)
            else:
                url, selector, limit, marker, timeout = self.args
                pages = navigate_growth(url, self.mode, marker, selector, limit, timeout, self.idle_limit, cancel=self.cancel, progress=self.message.emit, driver_factory=session.create)
            for page in pages:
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
        tabs = QTabWidget()
        layout.addWidget(tabs, 2)
        quick = QWidget()
        quick_layout = QVBoxLayout(quick)
        tabs.addTab(quick, 'Quick Navigation')
        self.builder = ActionBuilder(self.start_actions, self)
        tabs.addTab(self.builder, 'Browser Action Builder')
        self.session_panel = QWidget()
        session_form = QFormLayout(self.session_panel)
        self.profile_root = Path.home() / '.universal_scraper_builder' / 'browser_profiles'
        self.persistent = QCheckBox('Reuse local Chrome profile (cookies and site storage)')
        self.profile_name = QLineEdit('Default')
        self.manual = QCheckBox('Pause after opening website for manual sign-in')
        self.auth_marker = QLineEdit()
        self.auth_marker.setPlaceholderText('Optional CSS selector visible only when signed in')
        self.auth_timeout = QSpinBox()
        self.auth_timeout.setRange(15,1800)
        self.auth_timeout.setValue(300)
        self.session_status = QLabel('Check the current URL and profile to see local status.')
        self.check_profile = QPushButton('Check local profile')
        self.clear_profile_btn = QPushButton('Clear local profile')
        self.check_profile.clicked.connect(self.profile_status)
        self.clear_profile_btn.clicked.connect(self.remove_profile)
        self.open_session = QPushButton('Open Browser / Test Session')
        self.open_session.clicked.connect(lambda: self.start_actions([{'action':'capture'}],{}))
        for label, widget in [('Session mode',self.persistent),('Profile name',self.profile_name),('Manual sign-in',self.manual),('Login marker',self.auth_marker),('Manual timeout (seconds)',self.auth_timeout),('Local status',self.session_status)]:
            session_form.addRow(label,widget)
        session_form.addRow(self.check_profile,self.clear_profile_btn)
        session_form.addRow(self.open_session)
        session_form.addRow(QLabel('Profiles store private browser data locally. Only use websites you are authorised to access.'))
        tabs.addTab(self.session_panel,'Browser Sessions')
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
        self.actions = QSpinBox()
        self.actions.setRange(1,100)
        self.actions.setValue(5)
        self.idle = QSpinBox()
        self.idle.setRange(1,10)
        self.idle.setValue(2)
        form.addRow('Maximum growth actions (after initial page)',self.actions)
        form.addRow('Consecutive no-growth attempts',self.idle)
        quick_layout.addLayout(form)
        quick_layout.addWidget(QLabel('Load More / Scroll require a CSS marker matching each repeated content item. Captures are cumulative, not separate records.'))
        bar = QHBoxLayout()
        self.once = QPushButton("Test Single Click")
        self.run = QPushButton("Test Next-page Navigation")
        self.more = QPushButton("Test Load More")
        self.scroll = QPushButton("Test Infinite Scroll")
        self.more.clicked.connect(lambda: self.start(self.actions.value(), "load_more"))
        self.scroll.clicked.connect(lambda: self.start(self.actions.value(), "scroll"))
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.once.clicked.connect(lambda: self.start(2))
        self.run.clicked.connect(lambda: self.start(self.limit.value()))
        self.stop_btn.clicked.connect(self.stop)
        for button in (self.once,self.run,self.more,self.scroll):
            bar.addWidget(button)
        quick_layout.addLayout(bar)
        quick_layout.addStretch()
        # Stop stays visible on both sub-tabs.
        self.resume_btn = QPushButton('Resume after manual sign-in')
        self.resume_btn.setEnabled(False)
        self.resume_btn.clicked.connect(self.resume_session)
        controls = QHBoxLayout()
        controls.addWidget(self.resume_btn)
        controls.addWidget(self.stop_btn)
        layout.addLayout(controls)
        self.activity = QPlainTextEdit()
        self.activity.setReadOnly(True)
        layout.addWidget(self.activity,1)
        self.html = QPlainTextEdit()
        self.html.setReadOnly(True)
        layout.addWidget(QLabel("Last captured HTML"))
        layout.addWidget(self.html,2)
    def profile_status(self):
        try:
            path = profile_path(self.profile_root,self.main.url.text(),self.profile_name.text())
            self.session_status.setText('Local profile exists (login not verified)' if path.exists() else 'No saved local profile')
        except Exception as exc:
            self.session_status.setText(str(exc))

    def remove_profile(self):
        if self.thread is not None:
            return
        if QMessageBox.question(self,'Clear profile?','Delete this local Chrome profile and all its cookies and site storage?') != QMessageBox.Yes:
            return
        try:
            clear_profile(self.profile_root,self.main.url.text(),self.profile_name.text())
            self.profile_status()
        except Exception as exc:
            QMessageBox.warning(self,'Cannot clear profile',str(exc))

    def resume_session(self):
        if self.worker is not None:
            self.resume_btn.setEnabled(False)
            self.worker.resume.set()

    def start_actions(self, steps, variables):
        self.start(1, 'actions', steps, variables)

    def start(self, limit, mode='next', steps=None, variables=None):
        if self.thread is not None or self.main.thread is not None or self.main.workflow_builder.thread is not None or self.main.website_analysis.thread is not None:
            self.activity.appendPlainText("Another task is running.")
            return
        self.snapshots.clear()
        self.activity.clear()
        self.html.clear()
        self.worker = NavigationWorker(self.main.url.text(), self.selector.text(), limit, self.marker.text(), self.timeout.value(), mode, self.idle.value())
        self.worker.action_steps = steps or []
        self.worker.variables = variables or {}
        self.worker.session_config = dict(root=self.profile_root, url=self.main.url.text(), name=self.profile_name.text(), persistent=self.persistent.isChecked(), manual=self.manual.isChecked(), auth_timeout=self.auth_timeout.value(), authenticated_selector=self.auth_marker.text())
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.message.connect(self.activity.appendPlainText)
        self.worker.page.connect(self.capture)
        self.worker.waiting.connect(self.resume_btn.setEnabled)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.done)
        self.thread.finished.connect(self.thread.deleteLater)
        self.once.setEnabled(False)
        self.run.setEnabled(False)
        self.more.setEnabled(False)
        self.scroll.setEnabled(False)
        self.builder.setEnabled(False)
        self.session_panel.setEnabled(False)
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
        self.more.setEnabled(True)
        self.scroll.setEnabled(True)
        self.builder.setEnabled(True)
        self.session_panel.setEnabled(True)
        self.resume_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
