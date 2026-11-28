"""Offline snapshot and selector tools; expensive inspection runs in a worker."""
import json
from threading import Event
from PySide6.QtCore import QObject,QThread,Signal,Slot
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QPlainTextEdit,QTableWidget,QTableWidgetItem,QHeaderView,QComboBox,QMessageBox)
from universal_scraper_builder.core.html_diagnostics import make_snapshot,compare_snapshots,inspect_selectors
from universal_scraper_builder.core.selector_repair import investigate_fields
from .repair_dialog import RepairDialog

class InspectWorker(QObject):
    result=Signal(object)
    failed=Signal(str)
    finished=Signal()
    def __init__(self,fn,args):
        super().__init__()
        self.fn,self.args=fn,args
        self.cancel=Event()
    @Slot()
    def run(self):
        try:
            self.result.emit(self.fn(*self.args,cancel=self.cancel))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()

class InspectionDialog(QDialog):
    def __init__(self,main,snapshots,parent=None):
        super().__init__(parent)
        self.main,self.snapshots=main,snapshots
        self.thread=None
        self.worker=None
        self._close_pending=False
        self.setWindowTitle("HTML snapshots / selector diagnostics")
        self.resize(1120,740)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Capture loaded HTML explicitly. Snapshots are local memory only; raw HTML and values may contain private data."))
        self.source=QComboBox()
        self.source.addItems(["HTML Inspector loaded page","Automatic Website Analysis loaded page"])
        layout.addWidget(self.source)
        bar=QHBoxLayout()
        self.buttons=[]
        for label,callback in [("Capture A",lambda:self.capture("A")),("Capture B",lambda:self.capture("B")),("Compare A / B",self.compare),("Inspect Current Rules",self.inspect),("Clear Snapshots",self.clear)]:
            button=QPushButton(label)
            button.clicked.connect(callback)
            bar.addWidget(button)
            self.buttons.append(button)
        layout.addLayout(bar)
        repair=QPushButton('Investigate Missing Fields / Recommend Repairs')
        repair.clicked.connect(self.investigate)
        self.buttons.append(repair)
        layout.addWidget(repair)
        self._repair_result=None
        self.info=QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.status=QLabel("Ready")
        layout.addWidget(self.status)
        self.table=QTableWidget()
        layout.addWidget(self.table,1)
        self.details=QPlainTextEdit()
        self.details.setReadOnly(True)
        layout.addWidget(self.details,2)
        self.stop=QPushButton("Stop")
        self.stop.setEnabled(False)
        self.stop.clicked.connect(self.cancel)
        layout.addWidget(self.stop)
        close=QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        self.update_info()
    def page(self):
        return self.main.current_page if self.source.currentIndex()==0 else self.main.website_analysis.page
    def update_info(self):
        self.info.setText(" | ".join(f"{key}: {self.snapshots[key]['method']} {self.snapshots[key]['length']:,} chars — {self.snapshots[key]['url']}" if key in self.snapshots else key+": empty" for key in ("A","B")))
    def capture(self,key):
        page=self.page()
        if page is None:
            self.status.setText("Analyse a page using the selected source first.")
            return
        self.snapshots[key]=make_snapshot(page)
        self.update_info()
        self.status.setText("Captured "+key)
    def clear(self):
        self.snapshots.clear()
        self.update_info()
        self.table.setRowCount(0)
        self.details.clear()
        self.status.setText("Cleared")
    def compare(self):
        if not all(k in self.snapshots for k in ("A","B")):
            self.status.setText("Capture both snapshots first.")
            return
        self.start(compare_snapshots,(self.snapshots["A"],self.snapshots["B"]),self.show_comparison)
    def inspect(self):
        page=self.page()
        if page is None:
            self.status.setText("Analyse a page first.")
            return
        try:
            rules=self.main.collect_rules()
            container=self.main.container.text().strip() if self.main.extraction_mode.currentIndex()==1 else ""
        except Exception as exc:
            self.status.setText(str(exc))
            return
        self.start(inspect_selectors,(page.html,page.url,rules,container),self.show_inspection)
    def investigate(self):
        page=self.page()
        if page is None:
            self.status.setText('Analyse a page first.')
            return
        try:
            self._repair_rules=self.main.collect_rules()
            container=self.main.container.text().strip() if self.main.extraction_mode.currentIndex()==1 else ''
            if self.main.extraction_mode.currentIndex()==1 and not container:
                raise ValueError('Set a record container first.')
        except Exception as exc:
            self.status.setText(str(exc))
            return
        self._repair_result=None
        self.start(investigate_fields,(page.html,page.url,self._repair_rules,container),self.store_repair)
    @Slot(object)
    def store_repair(self,result):
        self._repair_result=result
    def start(self,fn,args,callback):
        if self.thread is not None:
            return
        self.thread=QThread(self)
        self.worker=InspectWorker(fn,args)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.result.connect(callback)
        self.worker.failed.connect(self.status.setText)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.finish_inspection)
        self.thread.finished.connect(self.thread.deleteLater)
        for b in self.buttons:
            b.setEnabled(False)
        self.stop.setEnabled(True)
        self.status.setText("Inspecting...")
        self.thread.start()
    def fill(self,headers,rows):
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row):
                item=QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                self.table.setItem(i,j,item)
        self.table.horizontalHeader().setSectionResizeMode(len(headers)-1,QHeaderView.Stretch)
    @Slot(object)
    def show_comparison(self,r):
        self.fill(["Tag","A count","B count"],r["tag_counts"])
        self.details.setPlainText("\n".join(r["changes"]) or "No differences in compared lines.")
        self.status.setText(f"Identical: {r['identical']} | {r['counts']} | Truncated: {r['truncated']}")
    @Slot(object)
    def show_inspection(self,r):
        keys=["field","selector","attribute","matches","missing","empty","populated","records","status","example"]
        self.fill(["Field","Selector","Attribute","Matches","Missing attr","Empty","Populated records","Sample records","Status","Example / error"],[[row[k] for k in keys] for row in r["rows"]])
        self.details.setPlainText(json.dumps(r,indent=2,ensure_ascii=False))
        self.status.setText(r["container_status"]+" | Raw inspection only; transformations and validations are not executed.")
    def cancel(self):
        if self.worker is not None:
            self.worker.cancel.set()
    @Slot()
    def finish_inspection(self):
        # Do not override QDialog.done(int), which accept/reject use to close.
        self.thread=self.worker=None
        for b in self.buttons:
            b.setEnabled(True)
        self.stop.setEnabled(False)
        if self._close_pending:
            self._close_pending=False
            self._repair_result=None
            super().reject()
        elif self._repair_result is not None:
            report=self._repair_result
            self._repair_result=None
            self.status.setText('Missing-field investigation complete')
            if RepairDialog(self.main,report,self._repair_rules,self).exec()==QDialog.Accepted:
                self.main.tabs.setCurrentIndex(1)
                super().accept()
    def reject(self):
        if self.thread is not None:
            self._close_pending=True
            self.cancel()
            self.status.setText("Stopping; window will close when inspection finishes.")
            return
        super().reject()
    def closeEvent(self,event):
        if self.thread is not None:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)
