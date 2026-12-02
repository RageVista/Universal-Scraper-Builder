"""Fixed-column table layout controller. Logical column and row indices remain stable."""
from dataclasses import replace
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QComboBox,QCheckBox,
    QPushButton,QLabel,QHeaderView,QListWidget,QListWidgetItem)
from PySide6.QtCore import Qt
from ..core.table_layouts import TABLES,DENSITIES,matching_layout
from ..core.preferences import save_preferences

class TableLayouts:
    def __init__(self,main):
        self.main=main
        self.tables={"rules":main.rules,"suggestions":main.suggestion_table,
            "stages":main.workflow_builder.table,"workers":main.workflow_builder.worker_table,
            "analysis":main.website_analysis.table,"diagnostics":main.diagnostics.table,
            "mapping":main.integration.table}
        self.original={}
        self.density={}
        self.touched=set()
        for key,table in self.tables.items():
            header=table.horizontalHeader()
            self.original[key]=(self.capture(key),[header.sectionResizeMode(i) for i in range(table.columnCount())],
                                table.verticalHeader().defaultSectionSize(),header.sectionsMovable())
            entry=matching_layout(main.preferences.table_layouts,key,self.headers(key))
            if entry:
                self.apply(key,entry)
            header.setSectionsMovable(True)
            header.sectionResized.connect(lambda *args,k=key:self.touched.add(k))
            header.sectionMoved.connect(lambda *args,k=key:self.touched.add(k))

    def headers(self,key):
        table=self.tables[key]
        return [table.horizontalHeaderItem(i).text() for i in range(table.columnCount())]

    def capture(self,key):
        table=self.tables[key]
        header=table.horizontalHeader()
        n=table.columnCount()
        old=self.main.preferences.table_layouts.get(key,{})
        # Hidden Qt sections report zero width; retain their previous width.
        return {"headers":self.headers(key),
                "widths":[max(20,min(2000,table.columnWidth(i) or (old.get("widths",[100]*n)[i] if len(old.get("widths",[]))==n else 100))) for i in range(n)],
                "order":[header.logicalIndex(i) for i in range(n)],
                "hidden":[i for i in range(n) if table.isColumnHidden(i)],
                "density":self.density.get(key,"Normal"),"alternating":table.alternatingRowColors()}

    def apply(self,key,entry):
        table=self.tables[key]
        header=table.horizontalHeader()
        for i in range(table.columnCount()):
            table.setColumnHidden(i,False)
            header.setSectionResizeMode(i,QHeaderView.ResizeMode.Interactive)
            table.setColumnWidth(i,entry["widths"][i])
        for visual,logical in enumerate(entry["order"]):
            header.moveSection(header.visualIndex(logical),visual)
        for i in entry["hidden"]:
            table.setColumnHidden(i,True)
        self.density[key]=entry["density"]
        table.verticalHeader().setDefaultSectionSize(DENSITIES[entry["density"]])
        table.setAlternatingRowColors(entry["alternating"])
        self.touched.add(key)

    def restore(self,key):
        entry,modes,height,movable=self.original[key]
        self.apply(key,entry)
        table=self.tables[key]
        header=table.horizontalHeader()
        for i,mode in enumerate(modes):
            header.setSectionResizeMode(i,mode)
        table.verticalHeader().setDefaultSectionSize(height)
        header.setSectionsMovable(True)
        self.density.pop(key,None)
        self.touched.discard(key)

    def collect(self):
        layouts=dict(self.main.preferences.table_layouts)
        for key in self.touched:
            layouts[key]=self.capture(key)
        return layouts

    def persist(self,layouts):
        p=replace(self.main.preferences,table_layouts=layouts)
        save_preferences(self.main.preferences_path,p)
        self.main.preferences=p
        self.main.preferences_warning=""

class TablesTab(QWidget):
    def __init__(self,main):
        super().__init__(main)
        self.main=main
        self.manager=None
        layout=QVBoxLayout(self)
        note=QLabel("Fixed-column tables only. Resize or drag headers directly after enabling manual widths. Sorting is unchanged to protect row identities.")
        note.setWordWrap(True)
        layout.addWidget(note)
        form=QFormLayout()
        self.table=QComboBox()
        for key,label in TABLES.items():
            self.table.addItem(label,key)
        self.density=QComboBox()
        self.density.addItems(list(DENSITIES))
        self.alternating=QCheckBox("Alternating row colours")
        form.addRow("Table",self.table)
        form.addRow("Row density",self.density)
        form.addRow(self.alternating)
        layout.addLayout(form)
        layout.addWidget(QLabel("Visible columns (at least one required)"))
        self.columns=QListWidget()
        layout.addWidget(self.columns,1)
        row=QHBoxLayout()
        for label,callback in (("Apply Layout",self.apply),("Reset Selected Table",self.reset_one),
                               ("Reset All Tables",self.reset_all)):
            button=QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        layout.addLayout(row)
        self.status=QLabel("Select a table.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.table.currentIndexChanged.connect(self.refresh)

    def bind(self,manager):
        self.manager=manager
        self.refresh()

    def refresh(self,*_):
        if not self.manager:
            return
        e=self.manager.capture(self.table.currentData())
        self.density.setCurrentText(e["density"])
        self.alternating.setChecked(e["alternating"])
        self.columns.clear()
        for i,label in enumerate(e["headers"]):
            item=QListWidgetItem(label)
            item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked if i in e["hidden"] else Qt.CheckState.Checked)
            self.columns.addItem(item)

    def apply(self):
        key=self.table.currentData()
        e=self.manager.capture(key)
        e["density"]=self.density.currentText()
        e["alternating"]=self.alternating.isChecked()
        e["hidden"]=[i for i in range(self.columns.count()) if self.columns.item(i).checkState()!=Qt.CheckState.Checked]
        if len(e["hidden"])==self.columns.count():
            self.status.setText("Keep at least one column visible.")
            return
        try:
            layouts=self.manager.collect()
            layouts[key]=e
            self.manager.persist(layouts)
            self.manager.apply(key,e)
            self.status.setText("Layout saved. Manual column resizing and reordering enabled.")
        except (OSError,ValueError) as exc:
            self.status.setText("Layout not saved: "+str(exc))

    def reset_one(self):
        key=self.table.currentData()
        try:
            layouts=self.manager.collect()
            layouts.pop(key,None)
            self.manager.persist(layouts)
            self.manager.restore(key)
            self.refresh()
            self.status.setText("Selected table restored.")
        except (OSError,ValueError) as exc:
            self.status.setText(str(exc))

    def reset_all(self):
        try:
            self.manager.persist({})
            for key in self.manager.tables:
                self.manager.restore(key)
            self.refresh()
            self.status.setText("All supported tables restored.")
        except (OSError,ValueError) as exc:
            self.status.setText(str(exc))
