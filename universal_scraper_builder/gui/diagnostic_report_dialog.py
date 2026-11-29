"""Explicit local export of privacy-minimised diagnostic snapshots."""
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QCheckBox,QPushButton,QFileDialog,QMessageBox)
from ..core.fetch import fetch_events
from ..core.timeline import timeline_events
from ..core.diagnostic_report import SECTIONS,build_diagnostic_report,write_diagnostic_report

class DiagnosticReportDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Diagnostic Report")
        layout=QVBoxLayout(self)
        notice=QLabel("Export retained diagnostics only. URLs, headers, stage names, HTML bodies, configuration and extracted records are omitted. Review the report before sharing.")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        self.sections={}
        for key in SECTIONS:
            box=QCheckBox(key.replace("_"," ").title())
            box.setChecked(True)
            self.sections[key]=box
            layout.addWidget(box)
        for label,action in [("Export JSON",lambda: self.save("json")),("Export HTML",lambda: self.save("html")),("Close",self.close)]:
            button=QPushButton(label)
            button.clicked.connect(action)
            layout.addWidget(button)

    def save(self,format):
        selected=[key for key,box in self.sections.items() if box.isChecked()]
        if not selected:
            QMessageBox.warning(self,"Diagnostic report","Select at least one section.")
            return
        path,_=QFileDialog.getSaveFileName(self,"Export diagnostics","diagnostics."+format,format.upper()+" (*."+format+")")
        if not path:
            return
        if not path.lower().endswith("."+format):
            path+="."+format
        try:
            report=build_diagnostic_report(fetch_events(),timeline_events(),selected)
            write_diagnostic_report(path,report,format)
            QMessageBox.information(self,"Diagnostic report","Saved: "+path)
        except (OSError,ValueError) as exc:
            QMessageBox.warning(self,"Diagnostic report",str(exc))
