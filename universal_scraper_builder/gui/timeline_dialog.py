"""Read-only workflow timeline; polling and clipboard stay on GUI thread."""
import json
from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
    QTableWidget,QTableWidgetItem,QAbstractItemView,QHeaderView,QApplication,QLineEdit)
from ..core.timeline import timeline_events,clear_timeline

class TimelineDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle("Workflow Timeline")
        self.resize(1250,600)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Last 2000 workflow events • elapsed time per run • URLs redacted"))
        bar=QHBoxLayout()
        self.search=QLineEdit()
        self.search.setPlaceholderText("Filter run, stage, status or URL")
        bar.addWidget(self.search)
        for label,callback in [("Copy Selected",self.copy_selected),("Clear",self.clear),("Close",self.close)]:
            button=QPushButton(label)
            button.clicked.connect(callback)
            bar.addWidget(button)
        layout.addLayout(bar)
        self.keys=("run_id","elapsed_ms","kind","name","slot","input","page","status","progress","url","error_type")
        self.table=QTableWidget(0,len(self.keys))
        self.table.setHorizontalHeaderLabels(["Run ID","Elapsed s","Event","Stage","Worker","Input","Page","Status","Progress","URL","Error"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        for index,width in enumerate((85,85,85,150,55,55,55,160,80,240,110)):
            self.table.setColumnWidth(index,width)
        self.table.horizontalHeader().setSectionResizeMode(9,QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.rows=[]
        self.signature=None
        self.search.textChanged.connect(self.refresh)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(750)
        self.refresh()

    def refresh(self,*_):
        rows=timeline_events()
        query=self.search.text().strip().lower()
        signature=(tuple(r["sequence"] for r in rows),query)
        if signature==self.signature:
            return
        self.signature=signature
        row=self.table.currentRow()
        selected=self.rows[row]["sequence"] if 0<=row<len(self.rows) else None
        self.rows=[r for r in rows if query in json.dumps(r).lower()]
        self.table.setRowCount(len(self.rows))
        for i,r in enumerate(self.rows):
            for j,key in enumerate(self.keys):
                raw = r.get(key,"")
                value = raw
                if key == "run_id":
                    value = str(raw)[:8]
                elif key == "elapsed_ms":
                    value = f"{raw / 1000:.3f}"
                elif key == "slot" and raw != "":
                    value = raw + 1
                elif key == "progress" and "total" in r:
                    value = f"{r.get('done', 0)}/{r['total']}"
                item=QTableWidgetItem(str(value))
                item.setToolTip(str(raw if key != "progress" else value))
                if key == "status":
                    status = str(value).lower()
                    color = ("#b91c1c" if "error" in status or "failed" in status else
                             "#a16207" if "retry" in status or "stopped" in status else
                             "#15803d" if status in ("completed","recovered") else None)
                    if color:
                        item.setForeground(QColor(color))
                self.table.setItem(i,j,item)
        self.table.clearSelection()
        self.table.setCurrentCell(-1,-1)
        for i,r in enumerate(self.rows):
            if r["sequence"]==selected:
                self.table.selectRow(i)
                break

    def copy_selected(self):
        row=self.table.currentRow()
        if 0<=row<len(self.rows):
            QApplication.clipboard().setText(json.dumps(self.rows[row],indent=2))

    def clear(self):
        clear_timeline()
        self.refresh()
