"""Read-only workflow result inspection, with bounded table display."""
import json
import logging
from time import perf_counter
from ..core.performance import parent_index, elapsed_ms
from .batch_updates import batch_updates
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QComboBox, QTableWidget,
    QTableWidgetItem, QPlainTextEdit, QTabWidget, QAbstractItemView, QHeaderView)
from universal_scraper_builder.core.results import display_value

class WorkflowResults(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.report = None
        self.parents = {}
        layout = QVBoxLayout(self)
        self.summary = QLabel("Run a workflow to view results.")
        layout.addWidget(self.summary)
        self.stage = QComboBox()
        self.stage.currentIndexChanged.connect(self.render_stage)
        layout.addWidget(self.stage)
        self.tabs = QTabWidget()
        self.table = QTableWidget()
        self.errors = QTableWidget()
        for table in (self.table, self.errors):
            table.verticalHeader().hide()
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.horizontalHeader().setSectionsMovable(True)
        self.table.itemSelectionChanged.connect(self.show_record)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        page = QWidget()
        record_layout = QVBoxLayout(page)
        record_layout.addWidget(self.table, 3)
        record_layout.addWidget(self.detail, 1)
        self.tabs.addTab(page, "Records")
        self.tabs.addTab(self.errors, "Errors")
        layout.addWidget(self.tabs)
        self.visible_records = []

    def clear(self):
        self.report = None
        self.stage.clear()
        self.visible_records = []
        self.table.clear()
        self.table.setRowCount(0)
        self.errors.clear()
        self.errors.setRowCount(0)
        self.detail.clear()
        self.summary.setText("Run a workflow to view results.")

    def set_report(self, report):
        self.clear()
        self.report = report
        self.parents = parent_index(report)
        stages = report["stages"]
        self.summary.setText(f"{report['status']} | {len(stages)} stages | "
                             f"{sum(len(s['records']) for s in stages)} records | "
                             f"{sum(len(s['errors']) for s in stages)} errors")
        self.stage.blockSignals(True)
        for s in stages:
            self.stage.addItem(f"{s['name']} ({len(s['records'])} records)")
        self.stage.blockSignals(False)
        self.render_stage()

    def fill(self, table, headers, rows):
        started=perf_counter()
        with batch_updates(table):
            table.clear()
            table.setColumnCount(len(headers))
            table.setHorizontalHeaderLabels(headers)
            table.setRowCount(len(rows))
            for i, row in enumerate(rows):
                for j, value in enumerate(row):
                    value = str(value)
                    item = QTableWidgetItem(value)
                    item.setToolTip(value)
                    table.setItem(i, j, item)
            table.horizontalHeader().setResizeContentsPrecision(50)
            table.resizeColumnsToContents()
            for j in range(len(headers)):
                table.setColumnWidth(j, min(360, max(65, table.columnWidth(j))))
        logging.getLogger(__name__).info('Performance: workflow table GUI %.1f ms; %d rows',elapsed_ms(started),len(rows))

    def render_stage(self, *_args):
        i = self.stage.currentIndex()
        if self.report is None or not 0 <= i < len(self.report["stages"]):
            return
        s = self.report["stages"][i]
        self.visible_records = s["records"][:5000]
        keys = list(dict.fromkeys(k for record in self.visible_records for k in record["data"]))
        self.fill(self.table, ["#", "Parent ID", "Page URL"] + keys,
                  [[n+1, rec["parent_id"] or "", rec["url"]] +
                   [display_value(rec["data"].get(k, "")) for k in keys]
                   for n, rec in enumerate(self.visible_records)])
        self.fill(self.errors, ["URL", "Field", "Message"],
                  [[err.get("url",""), err.get("field",""), err.get("message","")]
                   for err in s["errors"][:5000]])
        self.detail.setPlainText(f"{len(self.visible_records)} of {len(s['records'])} records displayed. Select a row for full values and parent details. JSON export retains all results.")

    def show_record(self):
        row = self.table.currentRow()
        if self.report is None or not 0 <= row < len(self.visible_records):
            return
        rec = self.visible_records[row]
        parent_id = rec.get("parent_id")
        parent = self.parents.get(parent_id) if parent_id else None
        self.detail.setPlainText(json.dumps({"record": rec, "parent": parent}, indent=2, ensure_ascii=False))
