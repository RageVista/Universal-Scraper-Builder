"""Explicitly saved local preferences; no changes to active workflow data."""
from pathlib import Path
from dataclasses import replace
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QGroupBox,
    QCheckBox,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit,QPushButton,QLabel,QFileDialog,QMessageBox,QTabWidget)
from ..core.preferences import Preferences,TABS,save_preferences
from .appearance_tab import AppearanceTab
from .tables_tab import TablesTab
from ..version import APP_NAME, version_string, MILESTONE
import sys
import platform
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from ..core.app_data import backup_data

class SettingsTab(QWidget):
    def __init__(self, main):
        super().__init__(main)
        self.main=main
        outer=QVBoxLayout(self)
        tabs=QTabWidget()
        outer.addWidget(tabs)
        general_page=QWidget()
        tabs.addTab(general_page,'General')
        layout=QVBoxLayout(general_page)
        note=QLabel("Application defaults only. Startup tab, fetch mode and pages apply on restart; workers and delay apply to newly added stages. Existing workflows are unchanged.")
        note.setWordWrap(True)
        layout.addWidget(note)
        general=QGroupBox("General")
        form=QFormLayout(general)
        self.remember=QCheckBox("Remember window size and position")
        self.startup=QComboBox()
        self.startup.addItems(TABS)
        form.addRow(self.remember)
        form.addRow("Startup tab",self.startup)
        layout.addWidget(general)
        scraping=QGroupBox("Scraping defaults")
        form=QFormLayout(scraping)
        self.mode=QComboBox()
        self.mode.addItems(["requests","selenium"])
        self.pages=QSpinBox()
        self.pages.setRange(1,100)
        self.workers=QSpinBox()
        self.workers.setRange(1,10)
        self.delay=QDoubleSpinBox()
        self.delay.setRange(0,60)
        self.delay.setSingleStep(0.25)
        self.delay.setSuffix(" s")
        for label,widget in [("Fetch mode",self.mode),("Maximum pages",self.pages),
                             ("Workers",self.workers),("Request start delay",self.delay)]:
            form.addRow(label,widget)
        layout.addWidget(scraping)
        storage=QGroupBox("Storage")
        form=QFormLayout(storage)
        db=QLineEdit(str(main.db_path))
        db.setReadOnly(True)
        form.addRow("Configuration database",db)
        path=QLineEdit(str(main.preferences_path))
        path.setReadOnly(True)
        form.addRow("Preferences file",path)
        self.directory=QLineEdit()
        self.directory.setPlaceholderText("Default file dialog location")
        row=QHBoxLayout()
        row.addWidget(self.directory,1)
        browse=QPushButton("Browse")
        browse.clicked.connect(self.browse)
        row.addWidget(browse)
        form.addRow("Export directory",row)
        layout.addWidget(storage)
        bar=QHBoxLayout()
        reset=QPushButton("Restore Defaults")
        reset.clicked.connect(self.reset)
        bar.addWidget(reset)
        bar.addStretch()
        save=QPushButton("Save Settings")
        save.clicked.connect(self.save)
        bar.addWidget(save)
        layout.addLayout(bar)
        self.status=QLabel(main.preferences_warning or "Settings loaded.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch()
        self.populate(main.preferences)
        self.appearance_tab=AppearanceTab(main)
        tabs.addTab(self.appearance_tab,'Appearance')
        self.tables_tab=TablesTab(main)
        tabs.addTab(self.tables_tab,'Tables')
        about=QWidget()
        form=QFormLayout(about)
        from PySide6.QtWidgets import QApplication
        logo=QLabel()
        logo.setPixmap(QApplication.windowIcon().pixmap(96,96))
        form.addRow(logo)
        for label,value in [('Application',APP_NAME),('Version',version_string()),('Milestone',MILESTONE),('Runtime','Packaged' if getattr(sys,'frozen',False) else 'Python source'),('Python',platform.python_version()),('Data directory',str(main.db_path.parent))]:
            field=QLineEdit(value)
            field.setReadOnly(True)
            form.addRow(label,field)
        tabs.addTab(about,'About')
        data_page=QWidget()
        data_layout=QVBoxLayout(data_page)
        data_note=QLabel("Back up saved configurations, history, preferences and custom templates. Backups are local, unencrypted, and may contain private URLs or custom rules. Restore by launching with --data-dir pointing to a backup copy; no automatic merge or overwrite.")
        data_note.setWordWrap(True)
        data_layout.addWidget(data_note)
        folder=QLineEdit(str(main.db_path.parent))
        folder.setReadOnly(True)
        data_layout.addWidget(folder)
        open_folder=QPushButton("Open Data Folder")
        open_folder.clicked.connect(lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(main.db_path.parent))))
        data_layout.addWidget(open_folder)
        backup=QPushButton("Create Data Backup")
        backup.clicked.connect(self.create_backup)
        data_layout.addWidget(backup)
        self.backup_status=QLabel("Close other instances before making a backup.")
        self.backup_status.setWordWrap(True)
        data_layout.addWidget(self.backup_status)
        data_layout.addStretch()
        tabs.addTab(data_page,'Data')

    def create_backup(self):
        m=self.main
        if any(x.thread is not None for x in (m,m.workflow_builder,m.navigation,m.website_analysis)) or m.workflow_builder.editing_id is not None:
            self.backup_status.setText("Finish active tasks and stage edits first.")
            return
        parent=QFileDialog.getExistingDirectory(self,"Choose backup destination")
        if not parent:
            return
        try:
            path=backup_data(m.db_path.parent,parent)
            self.backup_status.setText("Backup created: "+str(path))
        except Exception as exc:
            self.backup_status.setText("Backup failed: "+str(exc))

    def populate(self,p):
        self.remember.setChecked(p.remember_window)
        self.startup.setCurrentText(p.startup_tab)
        self.mode.setCurrentText(p.fetch_mode)
        self.pages.setValue(p.max_pages)
        self.workers.setValue(p.workers)
        self.delay.setValue(p.request_delay)
        self.directory.setText(p.export_directory)

    def browse(self):
        path=QFileDialog.getExistingDirectory(self,"Default export directory",self.directory.text())
        if path:
            self.directory.setText(path)

    def reset(self):
        self.populate(Preferences())
        self.status.setText("Defaults staged. Click Save Settings to apply.")

    def save(self):
        directory=self.directory.text().strip()
        if directory and (not Path(directory).is_absolute() or not Path(directory).is_dir()):
            self.status.setText("Choose an existing absolute export directory.")
            return
        p=replace(self.main.preferences,remember_window=self.remember.isChecked(),startup_tab=self.startup.currentText(),
            fetch_mode=self.mode.currentText(),max_pages=self.pages.value(),workers=self.workers.value(),
            request_delay=self.delay.value(),export_directory=directory,
            geometry=bytes(self.main.saveGeometry()).hex() if self.remember.isChecked() else "")
        try:
            save_preferences(self.main.preferences_path,p)
        except (OSError,ValueError) as exc:
            self.status.setText("Settings not saved: "+str(exc))
            return
        self.main.preferences=p
        self.main.preferences_warning=""
        self.status.setText("Settings saved. Startup defaults apply on restart; active editor unchanged.")
