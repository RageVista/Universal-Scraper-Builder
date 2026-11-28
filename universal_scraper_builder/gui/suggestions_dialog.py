"""Review detected fields and pagination before applying explicit selections."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QTableWidget,QTableWidgetItem,QHeaderView,
    QPushButton,QHBoxLayout,QMessageBox,QCheckBox,QAbstractItemView)

class SuggestionsDialog(QDialog):
    def __init__(self,main,report,container,fields,pagination,parent=None):
        super().__init__(parent)
        self.main,self.report,self.container=main,report,container
        self.fields,self.pagination=fields,pagination
        self.setWindowTitle("Automatic field and pagination suggestions")
        self.resize(1100,650)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Scope: "+(container or "Single page")+" — review suggested rules and sample values."))
        self.table=QTableWidget(0,7)
        self.table.setHorizontalHeaderLabels(["Use","Field","CSS selector","Attribute","Coverage %","Score","Example"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(6,QHeaderView.Stretch)
        layout.addWidget(self.table,2)
        self.rules=list(fields)
        first=next((p for p in pagination if p["mode"]=="url"),None)
        if first:
            self.rules.append(dict(field="next_page",selector=first["selector"],attribute="href",value_type="url",coverage=100,score=first["score"],example=first["example"]))
        self.table.setRowCount(len(self.rules))
        for row,rule in enumerate(self.rules):
            check=QTableWidgetItem()
            check.setFlags(Qt.ItemIsEnabled|Qt.ItemIsUserCheckable)
            check.setCheckState(Qt.Checked)
            self.table.setItem(row,0,check)
            for col,key in enumerate(("field","selector","attribute","coverage","score","example"),1):
                self.table.setItem(row,col,QTableWidgetItem(str(rule[key])))
        layout.addWidget(QLabel("Pagination candidates (not executed; infinite scrolling cannot be confirmed from static HTML)."))
        self.pages=QTableWidget(len(pagination),4)
        self.pages.setHorizontalHeaderLabels(["Method","CSS selector","Score","Target / label"])
        self.pages.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.pages.setSelectionMode(QAbstractItemView.SingleSelection)
        self.pages.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.pages.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch)
        for row,p in enumerate(pagination):
            for col,key in enumerate(("mode","selector","score","example")):
                self.pages.setItem(row,col,QTableWidgetItem(str(p[key])))
        layout.addWidget(self.pages,1)
        self.replace=QCheckBox("Replace all existing extraction rules (otherwise merge selected fields)")
        layout.addWidget(self.replace)
        bar=QHBoxLayout()
        apply=QPushButton("Apply Selected Fields")
        apply.clicked.connect(self.apply_fields)
        copy=QPushButton("Copy Browser Pagination to Test Bench")
        copy.clicked.connect(self.copy_navigation)
        close=QPushButton("Close")
        close.clicked.connect(self.reject)
        for b in (apply,copy,close):
            bar.addWidget(b)
        layout.addLayout(bar)
    def apply_fields(self):
        selected={r["field"]:{k:r[k] for k in ("selector","attribute","value_type")} for i,r in enumerate(self.rules) if self.table.item(i,0).checkState()==Qt.Checked}
        if not selected:
            return
        try:
            existing=self.main.collect_rules()
        except ValueError as exc:
            QMessageBox.warning(self,"Existing rules",str(exc))
            return
        if QMessageBox.question(self,"Apply suggestions","Apply selected fields, URL and record scope to the editor? Existing rules with matching names will be replaced; other rules are kept unless Replace is checked.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        rules={} if self.replace.isChecked() else existing
        rules.update(selected)
        self.main.url.setText(self.report["url"])
        self.main.mode.setCurrentText(self.report["fetch_method"])
        self.main.active_preset="Custom Website"
        self.main.preset.setCurrentText("Custom Website")
        self.main.set_rules(rules)
        self.main.set_record_container(self.container)
        # Do not silently test against HTML from a different page.
        self.main.current_page=None
        self.main.dom.clear()
        self.main.html_source.clear()
        self.main.suggestion_table.setRowCount(0)
        self.main.log("Applied automatic suggestions. Analyse URL before testing extraction.")
        self.main.tabs.setCurrentIndex(1)
        self.accept()
    def copy_navigation(self):
        row=self.pages.currentRow()
        if not 0<=row<len(self.pagination):
            return
        p=self.pagination[row]
        if p["mode"]=="url":
            QMessageBox.information(self,"URL pagination","Use the next_page field or existing URL pagination workflow.")
            return
        self.main.url.setText(self.report["url"])
        self.main.navigation.selector.setText(p["selector"])
        self.main.navigation.marker.setText(self.container)
        self.main.tabs.setCurrentWidget(self.main.navigation)
        self.accept()
