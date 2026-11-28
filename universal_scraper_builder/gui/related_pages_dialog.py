"""Explicitly review related links and sample workflow before applying."""
from copy import deepcopy
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QTableWidget,QTableWidgetItem,QHeaderView,
    QAbstractItemView,QPushButton,QPlainTextEdit,QMessageBox)

class RelatedPagesDialog(QDialog):
    def __init__(self,discovery,parent=None):
        super().__init__(parent)
        self.selected_index=None
        self.setWindowTitle("Related pages — select one sample to analyse")
        self.resize(1050,520)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Same-origin candidates from detected record links. No links have been followed."))
        self.table=QTableWidget(len(discovery["groups"]),4)
        self.table.setHorizontalHeaderLabels(["Source field","URL pattern","Unique URLs","Sample URL"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setColumnWidth(1,260)
        self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch)
        for i,group in enumerate(discovery["groups"]):
            for j,value in enumerate((group["field"],group["pattern"],len(group["urls"]),group["urls"][0])):
                item=QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                self.table.setItem(i,j,item)
        layout.addWidget(self.table)
        self.sample=QPushButton("Analyse Selected Sample / Suggest Workflow")
        self.sample.clicked.connect(self.choose)
        self.sample.setEnabled(bool(discovery["groups"]))
        layout.addWidget(self.sample)
        close=QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        if discovery["groups"]:
            self.table.selectRow(0)
    def choose(self):
        row=self.table.currentRow()
        if row>=0:
            self.selected_index=row
            self.accept()

class WorkflowProposalDialog(QDialog):
    def __init__(self,main,proposal,parent=None):
        super().__init__(parent)
        self.main,self.proposal=main,proposal
        self.setWindowTitle("Suggested workflow — review before applying")
        self.resize(850,650)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Sample analysed: "+proposal["sample"]))
        preview=QPlainTextEdit()
        preview.setReadOnly(True)
        lines=[]
        for s in proposal["stages"]:
            lines.extend([s.name, "URL: "+s.config.start_url, "Container: "+(s.config.record_container or "Single page"), "Source field: "+(s.source_field or "Starting URL")])
            for name,rule in s.config.selectors.items():
                lines.append(f"  {name}: {rule['selector']} [{rule['attribute']}]")
            lines.append("")
        preview.setPlainText("\n".join(lines+proposal["warnings"]))
        layout.addWidget(preview)
        apply=QPushButton("Apply Suggested Workflow")
        apply.clicked.connect(self.apply)
        layout.addWidget(apply)
        close=QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)
    def apply(self):
        builder=self.main.workflow_builder
        if builder.thread is not None or builder.editing_id is not None:
            QMessageBox.warning(self,"Workflow busy","Finish the current workflow or stage edit first.")
            return
        if QMessageBox.question(self,"Replace current workflow?","Replace the in-memory workflow with this proposal? Saved workflows are not changed until you save.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        builder.stages=deepcopy(self.proposal["stages"])
        builder.workflow_name.setText("Suggested Workflow")
        builder.report=None
        builder.refresh(builder.stages[0].id)
        builder.status.setText("Suggested workflow loaded. Review, validate and save before running.")
        self.main.tabs.setCurrentWidget(builder)
        self.accept()
