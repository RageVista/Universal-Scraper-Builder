"""Review missing records and explicitly apply a candidate to current editor rules."""
import json
from copy import deepcopy
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QPushButton,QPlainTextEdit,QMessageBox,QHBoxLayout,QComboBox)

class RepairDialog(QDialog):
    def __init__(self,main,report,original_rules,parent=None):
        super().__init__(parent)
        self.main,self.report,self.original_rules=main,report,original_rules
        self.setWindowTitle("Missing fields / recommended repairs")
        self.resize(1200,730)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Offline raw-value evidence only. Candidates are not proven semantically correct; review before applying."))
        self.filter=QComboBox()
        self.filter.addItem("All configured fields")
        for f in report["fields"]:
            self.filter.addItem(f["field"])
        layout.addWidget(self.filter)
        self.missing=QPlainTextEdit()
        self.missing.setReadOnly(True)
        layout.addWidget(self.missing,1)
        self.table=QTableWidget(0,10)
        self.table.setHorizontalHeaderLabels(["Field","Current selector","Proposed selector","Attribute","Before","After","Recovered","Changed","Ambiguous","Example"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setColumnWidth(1,150)
        self.table.setColumnWidth(2,160)
        self.table.horizontalHeader().setSectionResizeMode(9,QHeaderView.Stretch)
        layout.addWidget(self.table,2)
        self.details=QLabel()
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        bar=QHBoxLayout()
        for label,callback in [("Apply Selected Replacement",self.apply),("Close",self.reject)]:
            b=QPushButton(label)
            b.clicked.connect(callback)
            bar.addWidget(b)
        layout.addLayout(bar)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self.describe)
        self.refresh()
    def refresh(self,*_):
        field=self.filter.currentText() if self.filter.currentIndex()>0 else None
        rows=[f for f in self.report["fields"] if not field or f["field"]==field]
        lines=[self.report["status"]+(" — sample truncated" if self.report["truncated"] else "")]
        for f in rows:
            lines.append(f"{f['field']}: {f['populated']}/{f['total']} populated")
            for m in f["missing"]:
                lines.append(f"  Record {m['record']}: {m['reason']} | {m['context']}")
        self.missing.setPlainText("\n".join(lines))
        self.rows=[c for c in self.report["candidates"] if not field or c["field"]==field]
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows))
        for i,c in enumerate(self.rows):
            for j,value in enumerate([c["field"],c["current_selector"],c["selector"],c["attribute"],f"{c['before']}/{c['total']}",f"{c['after']}/{c['total']}",c["recovered"],c["changed"],c["ambiguous"],c["example"]]):
                item=QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                self.table.setItem(i,j,item)
        if self.rows:
            self.table.selectRow(0)
        self.table.blockSignals(False)
        self.describe()
    def describe(self):
        row=self.table.currentRow()
        self.details.setText((self.rows[row]["evidence"]+" | Changed = existing sampled values differ; ambiguous = multiple matching elements.") if 0<=row<len(self.rows) else "No evidence-supported improving candidates. Missing data may genuinely be absent.")
    def apply(self):
        row=self.table.currentRow()
        if not 0<=row<len(self.rows):
            return
        c=self.rows[row]
        try:
            rules=self.main.collect_rules()
            if rules!=self.original_rules:
                raise ValueError("Rules changed since investigation. Re-run investigation.")
            message=f"Replace {c['field']} selector with {c['selector']} and attribute with {c['attribute']}? Existing fallbacks, transformations, conditions and validations are retained. Re-test extraction afterward."
            if c["changed"] or c["ambiguous"]:
                message+=" Warning: existing sampled values differ or multiple elements match."
            if QMessageBox.question(self,"Apply candidate",message,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                return
            rules=deepcopy(rules)
            rules[c["field"]]["selector"]=c["selector"]
            rules[c["field"]]["attribute"]=c["attribute"]
            self.main.set_rules(rules)
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self,"Repair",str(exc))
