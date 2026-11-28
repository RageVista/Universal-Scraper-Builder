"""Review search and media candidates without executing or downloading anything."""
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QTableWidget,QTableWidgetItem,
    QHeaderView,QAbstractItemView,QPushButton,QLineEdit,QMessageBox,QApplication)
from universal_scraper_builder.core.media_discovery import search_steps

class DiscoveryDialog(QDialog):
    def __init__(self,main,report,forms,media,parent=None):
        super().__init__(parent)
        self.main,self.report,self.forms,self.media=main,report,forms,media
        self.setWindowTitle("Search and image / gallery discovery")
        self.resize(1150,700)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Search form candidates — review before running any browser actions."))
        self.search=self.table(forms,["Input selector","Submit selector","Method","Action URL","Score"],["selector","submit","method","action","score"])
        layout.addWidget(self.search,1)
        self.marker=QLineEdit()
        self.marker.setPlaceholderText("Optional result CSS marker for AJAX searches, e.g. #results")
        layout.addWidget(self.marker)
        copy=QPushButton("Copy Selected Search Actions to Browser Navigation")
        copy.clicked.connect(self.copy_search)
        layout.addWidget(copy)
        layout.addWidget(QLabel("Image and gallery references — URL candidates only; dimensions and full-size status not verified."))
        self.images=self.table(media,["Type","CSS selector","Attribute","Occurrences","Example URL"],["kind","selector","attribute","count","example"])
        layout.addWidget(self.images,2)
        bar=QHBoxLayout()
        for label,callback in [("Copy Selected URL",self.copy_url),("Close",self.accept)]:
            b=QPushButton(label)
            b.clicked.connect(callback)
            bar.addWidget(b)
        layout.addLayout(bar)
    def table(self,rows,headers,keys):
        table=QTableWidget(len(rows),len(keys))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.horizontalHeader().setSectionResizeMode(len(keys)-1,QHeaderView.Stretch)
        for i,row in enumerate(rows):
            for j,key in enumerate(keys):
                item=QTableWidgetItem(str(row[key]))
                item.setToolTip(str(row[key]))
                table.setItem(i,j,item)
        if rows:
            table.selectRow(0)
        return table
    def copy_search(self):
        row=self.search.currentRow()
        if not 0<=row<len(self.forms):
            return
        builder=self.main.navigation.builder
        if QMessageBox.question(self,"Copy search actions","Replace the test bench actions and set the analyzed URL? Review the generated waits before running.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        builder.steps=search_steps(self.forms[row],self.marker.text().strip())
        builder.refresh(0)
        self.main.url.setText(self.report["url"])
        self.main.tabs.setCurrentWidget(self.main.navigation)
        self.accept()
    def copy_url(self):
        row=self.images.currentRow()
        if 0<=row<len(self.media):
            QApplication.clipboard().setText(self.media[row]["example"])
