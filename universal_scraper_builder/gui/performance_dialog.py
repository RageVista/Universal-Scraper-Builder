"""Performance dashboard over independent bounded diagnostic histories."""
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QComboBox,QTabWidget,
    QWidget,QProgressBar)
from PySide6.QtCore import QTimer
from ..core.fetch import fetch_events
from ..core.timeline import timeline_events
from ..core.performance import performance_summary

def fmt(value, suffix=""):
    return "—" if value is None else f"{value:.2f}{suffix}"

class PerformanceDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle("Performance Statistics")
        self.resize(1100,680)
        layout=QVBoxLayout(self)
        notice=QLabel("Retained history only: up to 500 fetch attempts and 2000 workflow events. Histories are independent; browser action internals are not measured.")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        bar=QHBoxLayout()
        self.mode=QComboBox()
        self.mode.addItems(["All","requests","selenium"])
        bar.addWidget(QLabel("Fetch mode:"))
        bar.addWidget(self.mode)
        bar.addStretch()
        for label,callback in [("Refresh",self.refresh),("Close",self.close)]:
            b=QPushButton(label)
            b.clicked.connect(callback)
            bar.addWidget(b)
        layout.addLayout(bar)
        self.summary=QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.success=QProgressBar()
        self.success.setRange(0,100)
        layout.addWidget(self.success)
        self.retry=QLabel()
        self.retry.setWordWrap(True)
        layout.addWidget(self.retry)
        tabs=QTabWidget()
        layout.addWidget(tabs,1)
        self.methods=self.make_table(["Mode","Fetches","Success","Errors","Cancelled","Avg ms","Min ms","Max ms"])
        tabs.addTab(self.methods,"Fetch methods")
        self.slowest=self.make_table(["Mode","Outcome","Duration ms","URL"])
        tabs.addTab(self.slowest,"Slowest fetches")
        self.stages=self.make_table(["Run","Stage","Duration s","Status","Inputs processed"])
        tabs.addTab(self.stages,"Workflow stages")
        graph=QWidget()
        graph_layout=QVBoxLayout(graph)
        self.graph_rows=[]
        for _ in range(10):
            row=QHBoxLayout()
            label=QLabel()
            label.setMinimumWidth(90)
            progress=QProgressBar()
            progress.setRange(0,1000)
            row.addWidget(label)
            row.addWidget(progress,1)
            graph_layout.addLayout(row)
            self.graph_rows.append((label,progress))
        graph_layout.addStretch()
        tabs.addTab(graph,"Recent durations")
        self.signature=None
        self.mode.currentTextChanged.connect(self.refresh)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()

    def make_table(self,headers):
        table=QTableWidget(0,len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        return table

    def populate(self,table,rows):
        table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row):
                item=QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                table.setItem(i,j,item)

    def refresh(self,*_):
        fetches=fetch_events()
        timeline=timeline_events()
        mode=self.mode.currentText()
        sig=(tuple(r["sequence"] for r in fetches),tuple(r["sequence"] for r in timeline),mode)
        if sig==self.signature:
            return
        self.signature=sig
        selected=[r for r in fetches if mode=="All" or r.get("method")==mode]
        s=performance_summary(selected,timeline)
        self.summary.setText(f"Fetch attempts: {s['total']} | Success: {s['success']} | Errors: {s['error']} | Cancelled: {s['cancelled']} | Success rate: {fmt(s['success_rate'],'%')}\n"
                             f"Average: {fmt(s['average_ms'],' ms')} | Min: {fmt(s['min_ms'],' ms')} | Max: {fmt(s['max_ms'],' ms')} | Approx. observed fetches/s: {fmt(s['observed_fetches_per_s'])}")
        self.success.setValue(round(s["success_rate"] or 0))
        self.success.setFormat(fmt(s["success_rate"],"%")+" successful fetch attempts")
        self.retry.setText(f"All workflow modes (independent history): Retry attempts: {s['retry_attempts']} | Recovered: {s['recovered']} | Failed retries: {s['retry_failed']} | Recovery rate among resolved retries: {fmt(s['recovery_rate'],'%')}")
        self.populate(self.methods,[(m,v["total"],v["success"],v["error"],v["cancelled"],fmt(v["average_ms"]),fmt(v["min_ms"]),fmt(v["max_ms"])) for m,v in s["methods"].items()])
        self.populate(self.slowest,[(r.get("method",""),r.get("outcome",""),r["duration_ms"],r.get("requested_url","")) for r in s["slowest"]])
        self.populate(self.stages,[(r["run_id"][:8],r["name"],f"{r['duration_ms']/1000:.3f}",r["status"],f"{r['done']}/{r['total']}") for r in s["stages"]])
        recent=[r for r in selected[-10:] if r.get("duration_ms") is not None]
        maximum=max((r["duration_ms"] for r in recent),default=1) or 1
        for i,(label,progress) in enumerate(self.graph_rows):
            visible=i<len(recent)
            label.setVisible(visible)
            progress.setVisible(visible)
            if visible:
                r=recent[i]
                label.setText(str(r.get("method","")))
                progress.setValue(round(1000*r["duration_ms"]/maximum))
                progress.setFormat(f"{r['duration_ms']} ms")
                progress.setToolTip(r.get("requested_url",""))
