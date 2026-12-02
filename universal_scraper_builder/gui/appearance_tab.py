"""Appearance editor with scoped preview and explicit persistence."""
from dataclasses import replace
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QComboBox,
    QLineEdit,QPushButton,QLabel,QSpinBox,QColorDialog,QCheckBox,QTableWidget,QTableWidgetItem,
    QGroupBox,QScrollArea)
from PySide6.QtGui import QColor,QFont
from ..core.appearance import PRESETS,KEYS,MODES,validate_appearance,contrast_warnings
from ..core.preferences import Preferences,save_preferences
from .appearance_style import palette_for,stylesheet

class AppearanceTab(QWidget):
    def __init__(self,main):
        super().__init__(main)
        self.main=main
        outer=QVBoxLayout(self)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        content=QWidget()
        scroll.setWidget(content)
        layout=QVBoxLayout(content)
        form=QFormLayout()
        self.mode=QComboBox()
        self.mode.addItems(MODES)
        self.font=QSpinBox()
        self.font.setRange(9,18)
        self.font.setSuffix(" pt")
        form.addRow("Theme",self.mode)
        form.addRow("Font size",self.font)
        self.colors={}
        self.pick_buttons={}
        for key in KEYS:
            row=QHBoxLayout()
            edit=QLineEdit()
            pick=QPushButton("Choose…")
            pick.clicked.connect(lambda checked=False,k=key:self.choose(k))
            row.addWidget(edit)
            row.addWidget(pick)
            form.addRow(key.title(),row)
            self.colors[key]=edit
            self.pick_buttons[key]=pick
            edit.textChanged.connect(self.preview)
        layout.addLayout(form)
        self.sample=QGroupBox("Live preview — sample widgets")
        sample=QVBoxLayout(self.sample)
        sample.addWidget(QLineEdit("https://example.org/"))
        row=QHBoxLayout()
        row.addWidget(QPushButton("Example action"))
        disabled=QPushButton("Disabled")
        disabled.setEnabled(False)
        row.addWidget(disabled)
        sample.addLayout(row)
        for label,checked in (("Checked option",True),("Unchecked option",False)):
            check=QCheckBox(label)
            check.setChecked(checked)
            sample.addWidget(check)
        table=QTableWidget(3,2)
        table.setHorizontalHeaderLabels(["Field","Example"])
        table.setAlternatingRowColors(True)
        for r,values in enumerate((("Title","Atlas"),("Price","12.00"),("Status","Ready"))):
            for c,value in enumerate(values):
                table.setItem(r,c,QTableWidgetItem(value))
        table.selectRow(1)
        table.setMaximumHeight(150)
        sample.addWidget(table)
        layout.addWidget(self.sample)
        self.warning=QLabel()
        self.warning.setWordWrap(True)
        layout.addWidget(self.warning)
        buttons=QHBoxLayout()
        for label,action in (("Restore Appearance Defaults",self.reset),("Revert Unsaved Changes",self.revert),
                             ("Save Appearance",self.save)):
            button=QPushButton(label)
            button.clicked.connect(action)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.status=QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch()
        self.mode.currentTextChanged.connect(self.mode_changed)
        self.font.valueChanged.connect(self.preview)
        self.revert()

    def populate(self,p):
        self.mode.blockSignals(True)
        self.mode.setCurrentText(p.appearance_mode)
        self.mode.blockSignals(False)
        self.font.setValue(p.font_size)
        for key,edit in self.colors.items():
            edit.setText(PRESETS.get(p.appearance_mode,p.appearance_colors)[key])
        self.update_enabled()
        self.preview()

    def update_enabled(self):
        custom=self.mode.currentText()=="Custom"
        for key in KEYS:
            self.colors[key].setEnabled(custom)
            self.pick_buttons[key].setEnabled(custom)

    def mode_changed(self,mode):
        if mode in PRESETS:
            for key,value in PRESETS[mode].items():
                self.colors[key].setText(value)
        self.update_enabled()
        self.preview()

    def choose(self,key):
        color=QColorDialog.getColor(QColor(self.colors[key].text()),self)
        if color.isValid():
            self.colors[key].setText(color.name().upper())

    def values(self):
        return validate_appearance(self.mode.currentText(),{k:e.text().strip() for k,e in self.colors.items()},self.font.value())

    def preview(self,*_):
        if not hasattr(self,"sample"):
            return
        try:
            colors=self.values()
        except ValueError as exc:
            self.warning.setText(str(exc))
            return
        font=QFont(self.main.appearance.original_font)
        font.setPointSize(self.font.value())
        self.sample.setFont(font)
        if self.mode.currentText()=="System":
            self.sample.setPalette(self.main.appearance.original_palette)
            self.sample.setStyleSheet("")
            self.warning.setText("System appearance uses the platform palette captured at startup.")
        else:
            self.sample.setPalette(palette_for(colors))
            self.sample.setStyleSheet(stylesheet(colors))
            self.warning.setText("\n".join(contrast_warnings(colors)) or "Configured colour pairs meet recommended contrast thresholds.")

    def reset(self):
        self.populate(Preferences())
        self.status.setText("Appearance defaults staged; save to apply.")

    def revert(self):
        self.populate(self.main.preferences)
        self.status.setText("Saved appearance loaded.")

    def save(self):
        try:
            colors=self.values()
            p=replace(self.main.preferences,appearance_mode=self.mode.currentText(),
                      appearance_colors=colors,font_size=self.font.value())
            save_preferences(self.main.preferences_path,p)
        except (ValueError,OSError) as exc:
            self.status.setText("Appearance not saved: "+str(exc))
            return
        self.main.preferences=p
        self.main.preferences_warning=""
        self.main.appearance.apply(p)
        self.preview()
        self.status.setText("Appearance saved and applied.")
