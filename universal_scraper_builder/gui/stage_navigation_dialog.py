"""Navigation configuration for an individual workflow stage."""
from copy import deepcopy
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QFormLayout,QComboBox,QLineEdit,QSpinBox,
    QCheckBox,QLabel,QPushButton,QDialogButtonBox,QMessageBox)
from .action_builder import ActionBuilder
from universal_scraper_builder.core.workflow_navigation import NAVIGATION_MODES, validate_navigation

class StageNavigationDialog(QDialog):
    def __init__(self, stage, main, parent=None):
        super().__init__(parent)
        self.stage = stage
        self.main = main
        self.result_config = None
        self.setWindowTitle("Configure stage navigation")
        self.resize(780,650)
        n = stage.navigation
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Browser modes use Selenium. Session profiles stay local. Never enter passwords or tokens into saved action values."))
        form = QFormLayout()
        self.mode = QComboBox()
        for label, key in zip(["Follow extracted Next URL","Single page","Click Next button","Load More button","Infinite scrolling","Browser action sequence"],NAVIGATION_MODES):
            self.mode.addItem(label,key)
        self.mode.setCurrentIndex(max(0,self.mode.findData(n.get("mode","url"))))
        self.selector = QLineEdit(n.get("selector",""))
        self.marker = QLineEdit(n.get("marker",""))
        self.profile = QLineEdit(n.get("profile","Default"))
        self.auth_marker = QLineEdit(n.get("auth_marker",""))
        self.persistent = QCheckBox("Reuse local Chrome profile")
        self.persistent.setChecked(n.get("persistent",False))
        self.manual = QCheckBox("Pause for manual sign-in")
        self.manual.setChecked(n.get("manual",False))
        self.timeout = self.spin(1,60,n.get("timeout",15))
        self.actions = self.spin(1,100,n.get("max_actions",5))
        self.idle = self.spin(1,10,n.get("idle_limit",2))
        self.auth_timeout = self.spin(15,1800,n.get("auth_timeout",300))
        for label,widget in [("Navigation method",self.mode),("Click selector",self.selector),("Content marker",self.marker),("Wait timeout (s)",self.timeout),("Maximum growth actions",self.actions),("No-growth attempts",self.idle),("Session",self.persistent),("Profile",self.profile),("Manual authentication",self.manual),("Login marker",self.auth_marker),("Login timeout (s)",self.auth_timeout)]:
            form.addRow(label,widget)
        layout.addLayout(form)
        self.builder = ActionBuilder(lambda steps,variables:None,self)
        self.builder.run_btn.hide()
        self.builder.steps = deepcopy(n.get("steps",[]))
        self.builder.search.setText(n.get("variables",{}).get("search_term","Python"))
        self.builder.refresh()
        layout.addWidget(self.builder,1)
        self.import_btn = QPushButton("Copy actions from Browser Navigation test bench")
        self.import_btn.clicked.connect(self.copy_actions)
        layout.addWidget(self.import_btn)
        self.mode.currentIndexChanged.connect(self.update_mode)
        self.update_mode()
        buttons = QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def spin(self,low,high,value):
        widget=QSpinBox()
        widget.setRange(low,high)
        widget.setValue(value)
        return widget

    def update_mode(self,*_):
        mode=self.mode.currentData()
        self.builder.setVisible(mode=="actions")
        self.import_btn.setVisible(mode=="actions")
        self.selector.setEnabled(mode in ("next","load_more"))
        self.marker.setEnabled(mode in ("next","load_more","scroll"))
        self.actions.setEnabled(mode in ("load_more","scroll"))
        self.idle.setEnabled(mode in ("load_more","scroll"))
        for widget in (self.persistent,self.manual,self.profile,self.auth_marker,self.auth_timeout):
            widget.setEnabled(mode!="url")

    def copy_actions(self):
        source=self.main.navigation.builder
        self.builder.steps=deepcopy(source.steps)
        self.builder.search.setText(source.search.text())
        self.builder.refresh()

    def save(self):
        mode=self.mode.currentData()
        n=dict(mode=mode,selector=self.selector.text().strip(),marker=self.marker.text().strip(),
            timeout=self.timeout.value(),max_actions=self.actions.value(),idle_limit=self.idle.value(),
            persistent=mode!="url" and self.persistent.isChecked(),manual=mode!="url" and self.manual.isChecked(),
            profile=self.profile.text().strip(),auth_marker=self.auth_marker.text().strip() if mode!="url" else "",
            auth_timeout=self.auth_timeout.value())
        if mode=="actions":
            n.update(steps=deepcopy(self.builder.steps),variables={"search_term":self.builder.search.text()})
        trial=deepcopy(self.stage)
        trial.navigation=n
        if mode not in ("url","single") or n["persistent"] or n["manual"] or n["auth_marker"]:
            trial.config.fetch_mode="selenium"
        try:
            validate_navigation(trial)
        except (ValueError,TypeError,AttributeError) as exc:
            QMessageBox.warning(self,"Invalid navigation",str(exc))
            return
        self.result_config=(n,trial.config.fetch_mode)
        self.accept()
