"""Verification worker and report dialog."""
from threading import Event
from PySide6.QtCore import QObject,Signal,Slot
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QTableWidget,QTableWidgetItem,QHeaderView,QPushButton
from universal_scraper_builder.core.workflow_verification import verify_workflow

class VerificationWorker(QObject):
    progress=Signal(str)
    result=Signal(object)
    failed=Signal(str)
    finished=Signal()
    def __init__(self,stages):
        super().__init__()
        from copy import deepcopy
        self.stages=deepcopy(stages)
        self.cancel=Event()
    @Slot()
    def run(self):
        try:
            self.result.emit(verify_workflow(self.stages,self.cancel,self.progress.emit))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()

class VerificationDialog(QDialog):
    def __init__(self,report,parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scraper verification results")
        self.resize(1050,650)
        layout=QVBoxLayout(self)
        c=report["confidence"]
        layout.addWidget(QLabel(f"Field coverage: {c['score']}% | Output parity: {'Match' if report['parity'] else 'Different'} | Exit code: {report['exit_code']}"))
        layout.addWidget(QLabel("Passed bounded verification" if report["passed"] else "Review required — verification did not fully pass"))
        layout.addWidget(QLabel("Coverage measures populated fields, not semantic correctness. Live website changes can cause mismatches."))
        for row in c["stages"]:
            layout.addWidget(QLabel(f"{row['stage']}: {row['records']} records, {row['pages']} pages, {row['errors']} errors, coverage {row['score']}%"))
        rows=[(row["stage"],f["field"],f"{f['hits']}/{f['total']}",f["pages"],f["score"],f["review"]) for row in c["stages"] for f in row["fields"]]
        table=QTableWidget(len(rows),6)
        table.setHorizontalHeaderLabels(["Stage","Field","Populated","Pages","Coverage %","Review"])
        table.horizontalHeader().setSectionResizeMode(5,QHeaderView.Stretch)
        for i,row in enumerate(rows):
            for j,value in enumerate(row):
                table.setItem(i,j,QTableWidgetItem(str(value)))
        layout.addWidget(table)
        close=QPushButton("Close")
        close.clicked.connect(self.accept)
        layout.addWidget(close)
