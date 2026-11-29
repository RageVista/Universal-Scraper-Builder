"""Performance dashboard over independent bounded diagnostic histories."""
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QComboBox,QTabWidget,
    QWidget,QProgressBar,QGridLayout,QGroupBox,QFrame)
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
        self.metrics={}
        layout.addWidget(self.metric_grid("Fetch statistics", [("total","Attempts"),("success","Success"),("error","Errors"),("cancelled","Cancelled"),("average_ms","Average"),("min_ms","Minimum"),("max_ms","Maximum"),("observed_fetches_per_s","Approx. historical fetches/s")],4))
        self.success=QProgressBar()
        self.success.setRange(0,100)
        layout.addWidget(self.success)
        layout.addWidget(self.metric_grid("Recovery — all workflow modes", [("retry_attempts","Retries"),("recovered","Recovered"),("retry_failed","Failed retries"),("recovery_rate","Resolved recovery rate")],4))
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
            label.setMinimumWidth(240)
            label.setMaximumWidth(320)
            progress=QProgressBar()
            progress.setRange(0,1000)
            progress.setStyleSheet("QProgressBar {border:1px solid palette(mid); text-align:center;} QProgressBar::chunk {background:#6395c4;}")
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

    def metric_grid(self,title,fields,columns):
        group=QGroupBox(title)
        grid=QGridLayout(group)
        for i,(key,label) in enumerate(fields):
            panel=QFrame()
            panel.setFrameShape(QFrame.StyledPanel)
            box=QVBoxLayout(panel)
            box.addWidget(QLabel(label))
            value=QLabel("—")
            font=value.font()
            font.setPointSize(font.pointSize()+3)
            font.setBold(True)
            value.setFont(font)
            box.addWidget(value)
            self.metrics[key]=value
            grid.addWidget(panel,i//columns,i%columns)
        return group

    def make_table(self,headers):
        table=QTableWidget(0,len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        if "URL" in headers:
            table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(headers.index("URL"),QHeaderView.Stretch)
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
        for key,label in self.metrics.items():
            value=s[key]
            label.setText(fmt(value," ms" if key.endswith("_ms") else "%" if key=="recovery_rate" else "") if isinstance(value,float) or value is None or key.endswith("_ms") else str(value))
        self.success.setValue(round(s["success_rate"] or 0))
        self.success.setFormat(fmt(s["success_rate"],"%")+" successful fetch attempts")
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
                from urllib.parse import urlsplit
                url=r.get("requested_url","")
                name=urlsplit(url).path.rsplit("/",1)[-1] or urlsplit(url).netloc or url
                label.setText(str(r.get("method",""))+" | "+name[:35])
                label.setToolTip(url)
                progress.setValue(round(1000*r["duration_ms"]/maximum))
                progress.setFormat(f"{r['duration_ms']} ms")
                progress.setToolTip(r.get("requested_url",""))
