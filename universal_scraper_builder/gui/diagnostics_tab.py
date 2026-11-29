"""Process-local diagnostics view. UI refresh occurs only in the GUI thread."""
import json
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,
    QLineEdit,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QPlainTextEdit,QSplitter,QApplication)
from universal_scraper_builder.core.fetch import fetch_events,clear_fetch_events

class DiagnosticsTab(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.main=parent
        self.snapshots={}
        self.rows=[]
        self.signature=None
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("HTTP / fetch history — last 500 fetch() calls, in memory only. Browser navigation internals are not captured."))
        bar=QHBoxLayout()
        self.filter=QComboBox()
        self.filter.addItems(["All","Success","Error","Cancelled"])
        self.search=QLineEdit()
        self.search.setPlaceholderText("Filter URL, method or HTTP status")
        bar.addWidget(self.filter)
        bar.addWidget(self.search,1)
        for label,callback in [("Refresh",self.refresh),("Clear History",self.clear),("Copy Selected Details",self.copy_details)]:
            b=QPushButton(label)
            b.clicked.connect(callback)
            bar.addWidget(b)
        layout.addLayout(bar)
        tools=QPushButton('HTML Snapshots / Selector Diagnostics')
        tools.clicked.connect(self.open_inspection)
        layout.addWidget(tools)
        timeline=QPushButton("Workflow Timeline")
        timeline.clicked.connect(self.open_timeline)
        layout.addWidget(timeline)
        performance=QPushButton("Performance Statistics")
        performance.clicked.connect(self.open_performance)
        layout.addWidget(performance)
        report=QPushButton("Export Diagnostic Report")
        report.clicked.connect(self.open_report)
        layout.addWidget(report)
        self.summary=QLabel()
        layout.addWidget(self.summary)
        self.table=QTableWidget(0,7)
        self.table.setHorizontalHeaderLabels(["UTC time","Mode","HTTP","Outcome","ms","HTML chars","Requested URL"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(6,QHeaderView.Stretch)
        self.table.setColumnWidth(0,185)
        self.details=QPlainTextEdit()
        self.details.setReadOnly(True)
        split=QSplitter()
        from PySide6.QtCore import Qt
        split.setOrientation(Qt.Vertical)
        split.addWidget(self.table)
        split.addWidget(self.details)
        split.setSizes([320,250])
        layout.addWidget(split,1)
        layout.addWidget(QLabel("Query strings, URL credentials and non-allowlisted headers are omitted. URL paths may still be sensitive; review before sharing."))
        self.filter.currentTextChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self.show_details)
        self.timer=QTimer(self)
        self.timer.setInterval(750)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()
    def refresh(self,*_):
        events=fetch_events()
        mode=self.filter.currentText().lower()
        query=self.search.text().strip().lower()
        signature=(tuple(e["sequence"] for e in events),mode,query)
        if signature==self.signature:
            return
        self.signature=signature
        row=self.table.currentRow()
        selected=self.rows[row]["sequence"] if 0<=row<len(self.rows) else None
        self.rows=[e for e in reversed(events) if (mode=="all" or e["outcome"]==mode) and query in " ".join(str(e[k]) for k in ("requested_url","final_url","method","status_code")).lower()]
        self.summary.setText(f"Stored: {len(events)} | Showing: {len(self.rows)} | Success: {sum(e['outcome']=='success' for e in events)} | Errors: {sum(e['outcome']=='error' for e in events)} | Cancelled: {sum(e['outcome']=='cancelled' for e in events)}")
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows))
        for i,e in enumerate(self.rows):
            for j,key in enumerate(("timestamp","method","status_code","outcome","duration_ms","html_chars","requested_url")):
                value=e[key]
                item=QTableWidgetItem("—" if value is None else str(value))
                item.setToolTip(item.text())
                self.table.setItem(i,j,item)
        if self.rows:
            self.table.selectRow(next((i for i,e in enumerate(self.rows) if e["sequence"]==selected),0))
        self.table.blockSignals(False)
        self.show_details()
    def show_details(self):
        row=self.table.currentRow()
        self.details.setPlainText(json.dumps(self.rows[row],indent=2,ensure_ascii=False) if 0<=row<len(self.rows) else "")
    def clear(self):
        clear_fetch_events()
        self.refresh()
    def copy_details(self):
        if self.details.toPlainText():
            QApplication.clipboard().setText(self.details.toPlainText())
    def open_inspection(self):
        from .inspection_dialog import InspectionDialog
        InspectionDialog(self.main,self.snapshots,self).exec()

    def open_timeline(self):
        from .timeline_dialog import TimelineDialog
        TimelineDialog(self).exec()

    def open_performance(self):
        from .performance_dialog import PerformanceDialog
        PerformanceDialog(self).exec()

    def open_report(self):
        from .diagnostic_report_dialog import DiagnosticReportDialog
        DiagnosticReportDialog(self).exec()
