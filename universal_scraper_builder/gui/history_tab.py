"""History page; explicit opening, no automatic network activity."""
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QComboBox,
    QPushButton,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QMessageBox)
from PySide6.QtCore import Qt,QTimer
from .batch_updates import batch_updates
from ..core.history import domain_only

class HistoryTab(QWidget):
    def __init__(self,main):
        super().__init__(main)
        self.main=main
        self.entries=[]
        layout=QVBoxLayout(self)
        note=QLabel("Recent project references and latest execution summaries. Website entries retain only the domain. Opening a project does not run it.")
        note.setWordWrap(True)
        layout.addWidget(note)
        row=QHBoxLayout()
        self.search=QLineEdit()
        self.search.setPlaceholderText("Search project or domain")
        self.filter=QComboBox()
        self.filter.addItems(["All","Websites","Workflows","Favourites"])
        row.addWidget(self.search,1)
        row.addWidget(self.filter)
        layout.addLayout(row)
        self.table=QTableWidget(0,9)
        self.table.setHorizontalHeaderLabels(["Favourite","Project","Type","Domain","Last accessed (UTC)","Status","Records","Errors","Seconds"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        row=QHBoxLayout()
        for label,action in (("Open Configuration",self.open_selected),("Toggle Favourite",self.toggle),
                            ("Remove Entry",self.remove),("Clear History",self.clear),("Refresh",self.refresh)):
            button=QPushButton(label)
            button.clicked.connect(action)
            row.addWidget(button)
        layout.addLayout(row)
        self.status=QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.search_timer=QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(150)
        self.search_timer.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda _text:self.search_timer.start())
        self.filter.currentTextChanged.connect(self.refresh)
        self.refresh()

    def record(self,*args,**kwargs):
        try:
            if self.main.history_store is not None:
                self.main.history_store.record(*args,**kwargs)
                self.refresh()
        except Exception as exc:
            self.status.setText("History unavailable: "+str(exc))

    def refresh(self,*_):
        try:
            rows=self.main.history_store.rows() if self.main.history_store else []
        except Exception as exc:
            self.status.setText("History unavailable: "+str(exc))
            return
        term=self.search.text().casefold()
        mode=self.filter.currentText()
        self.entries=[r for r in rows if (mode=="All" or mode=="Favourites" and r["pinned"]
            or mode=="Workflows" and r["kind"]=="Workflow" or mode=="Websites" and r["kind"] in ("Site","Website"))
            and term in (r["label"]+" "+r["domain"]).casefold()]
        with batch_updates(self.table):
            self.table.setRowCount(len(self.entries))
            for i,r in enumerate(self.entries):
                values=("Yes" if r["pinned"] else "",r["label"],r["kind"],r["domain"],
                    r["accessed"][:19].replace("T"," "),r["status"],r["records"],r["errors"],
                    None if r["duration"] is None else f'{r["duration"]:.1f}')
                for j,v in enumerate(values):
                    item=QTableWidgetItem("" if v is None else str(v))
                    self.table.setItem(i,j,item)
        self.status.setText(f"{len(self.entries)} history entries" if self.main.history_store else "History storage unavailable.")

    def selected(self):
        row=self.table.currentRow()
        return self.entries[row] if 0<=row<len(self.entries) else None

    def open_selected(self):
        r=self.selected()
        if not r:
            return
        m=self.main
        if any(x.thread is not None for x in (m,m.workflow_builder,m.navigation,m.website_analysis)) or m.workflow_builder.editing_id is not None:
            self.status.setText("Finish the active task or stage edit first.")
            return
        if r["kind"]=="Workflow":
            index=m.workflow_builder.saved.findText(r["ref"],Qt.MatchFlag.MatchExactly)
            if index<0:
                self.status.setText("Saved workflow not found.")
                return
            m.workflow_builder.saved.setCurrentIndex(index)
            m.workflow_builder.load_workflow()
            m.tabs.setCurrentWidget(m.workflow_builder)
        elif r["kind"]=="Site":
            index=m.site_list.findData(int(r["ref"]))
            if index<0:
                self.status.setText("Saved site not found.")
                return
            if QMessageBox.question(self,"Open site","Replace current editor configuration?")!=QMessageBox.StandardButton.Yes:
                return
            m.site_list.setCurrentIndex(index)
            m.load_site()
            m.tabs.setCurrentWidget(m.selector_page)
        else:
            self.status.setText("Domain-only activity has no saved configuration. Load a saved Site entry instead.")

    def toggle(self):
        r=self.selected()
        if r:
            self.change(lambda:self.main.history_store.pin(r["kind"],r["ref"],not r["pinned"]))

    def remove(self):
        r=self.selected()
        if r:
            self.change(lambda:self.main.history_store.remove(r["kind"],r["ref"]))

    def clear(self):
        if self.main.history_store and QMessageBox.question(self,"Clear history","Remove all history and favourites? Saved configurations and workflows are unaffected.")==QMessageBox.StandardButton.Yes:
            self.change(self.main.history_store.clear)

    def change(self,action):
        try:
            action()
            self.refresh()
        except Exception as exc:
            self.status.setText("History update failed: "+str(exc))
