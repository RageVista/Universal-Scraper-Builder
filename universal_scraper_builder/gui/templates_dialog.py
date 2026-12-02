"""Local structural template library. Loading never executes a workflow."""
from pathlib import Path
from uuid import uuid4
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QLabel,QPlainTextEdit,
    QLineEdit,QPushButton,QInputDialog,QFileDialog,QMessageBox)
from ..core.workflow_templates import builtins,from_stages,instantiate,read_template,write_template,validate_template
from ..core.demo_workflow import demo_stages

class TemplatesDialog(QDialog):
    def __init__(self,builder):
        super().__init__(builder)
        self.builder=builder
        self.directory=builder.main.db_path.parent/"workflow_templates"
        self.setWindowTitle("Workflow Templates")
        self.resize(780,540)
        layout=QVBoxLayout(self)
        note=QLabel("Structural templates only: field names, types, stage relationships and page limits. Selectors and site-specific rules must be configured again. Loading does not run or save a workflow.")
        note.setWordWrap(True)
        layout.addWidget(note)
        demo=QPushButton('Load Books to Scrape Demo (preconfigured)')
        demo.clicked.connect(self.load_demo)
        layout.addWidget(demo)
        self.library=QComboBox()
        layout.addWidget(self.library)
        self.preview=QPlainTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview,1)
        self.url=QLineEdit(builder.main.url.text())
        self.url.setPlaceholderText("New website start URL")
        layout.addWidget(QLabel("Start URL"))
        layout.addWidget(self.url)
        self.status=QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row=QHBoxLayout()
        for label,action in (("Save Current Structure",self.save_current),("Duplicate",self.duplicate),
                             ("Import JSON",self.import_json),("Export JSON",self.export_json),("Delete Custom",self.delete)):
            b=QPushButton(label)
            b.clicked.connect(action)
            row.addWidget(b)
        layout.addLayout(row)
        row=QHBoxLayout()
        row.addStretch()
        for label,action in (("Close",self.reject),("Load Template",self.load)):
            b=QPushButton(label)
            b.clicked.connect(action)
            row.addWidget(b)
        layout.addLayout(row)
        self.library.currentIndexChanged.connect(self.show_preview)
        self.refresh()

    def refresh(self,selected=None):
        self.library.blockSignals(True)
        self.library.clear()
        for data in builtins():
            self.library.addItem("Built-in: "+data["name"],(None,data))
        bad=0
        for path in sorted(self.directory.glob("*.json")):
            try:
                data=read_template(path)
                self.library.addItem("Custom: "+data["name"],(str(path),data))
                if str(path)==selected:
                    self.library.setCurrentIndex(self.library.count()-1)
            except (OSError,ValueError,TypeError,RecursionError):
                bad+=1
        self.library.blockSignals(False)
        self.show_preview()
        if bad:
            self.status.setText(f"{bad} invalid template file(s) skipped.")

    def show_preview(self,*_):
        entry=self.library.currentData()
        if not entry:
            return
        _,data=entry
        lines=[data["name"],""]
        for i,s in enumerate(data["stages"]):
            lines.append(f"{i+1}. {s['name']} — {s['pages']} page(s)")
            if s["source"] is not None:
                lines.append(f"   Source: stage {s['source']+1} / {s['source_field']}")
            lines.extend(f"   {f['name']} ({f['type']}) — selector required" for f in s["fields"])
        self.preview.setPlainText("\n".join(lines))

    def store(self,data):
        path=self.directory/(uuid4().hex+".json")
        write_template(path,data)
        self.refresh(str(path))
        self.status.setText("Custom template saved.")

    def save_current(self):
        name,ok=QInputDialog.getText(self,"Save template","Template name")
        if ok:
            try:
                self.store(from_stages(name,self.builder.stages))
            except (OSError,ValueError,TypeError) as exc:
                self.status.setText(str(exc))

    def duplicate(self):
        _,data=self.library.currentData()
        name,ok=QInputDialog.getText(self,"Duplicate template","New template name",text=data["name"]+" copy")
        if ok:
            try:
                self.store(validate_template(dict(data,name=name)))
            except (OSError,ValueError,TypeError) as exc:
                self.status.setText(str(exc))

    def import_json(self):
        path,_=QFileDialog.getOpenFileName(self,"Import structural template","","JSON (*.json)")
        if path:
            try:
                self.store(read_template(path))
            except (OSError,ValueError,TypeError,RecursionError) as exc:
                self.status.setText("Import rejected: "+str(exc))

    def export_json(self):
        _,data=self.library.currentData()
        path,_=QFileDialog.getSaveFileName(self,"Export template",self.builder.main.default_export_path("workflow_template.json"),"JSON (*.json)")
        if path:
            try:
                write_template(path,data)
                self.status.setText("Template exported.")
            except (OSError,ValueError,TypeError) as exc:
                self.status.setText(str(exc))

    def delete(self):
        path,data=self.library.currentData()
        if path is None:
            self.status.setText("Built-in templates cannot be deleted.")
            return
        if QMessageBox.question(self,"Delete template","Delete this custom template? Saved workflows are unaffected.",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        try:
            Path(path).unlink()
            self.refresh()
            self.status.setText("Custom template deleted.")
        except OSError as exc:
            self.status.setText(str(exc))

    def load_demo(self):
        stages=demo_stages()
        if not self.builder.clear_stages():
            return
        self.builder.stages=stages
        self.builder.workflow_name.clear()
        self.builder.refresh(stages[0].id)
        self.builder.status.setText('Books demo loaded. Validate Workflow, then Run Full Workflow when ready. Save under a new name if desired.')
        self.accept()

    def load(self):
        _,data=self.library.currentData()
        p=self.builder.main.preferences
        try:
            stages=instantiate(data,self.url.text().strip(),p.workers,p.request_delay)
        except (ValueError,TypeError) as exc:
            self.status.setText(str(exc))
            return
        if not self.builder.clear_stages():
            return
        self.builder.stages=stages
        # Leave name empty so saving cannot silently overwrite an existing workflow.
        self.builder.workflow_name.clear()
        self.builder.refresh(stages[0].id)
        self.builder.status.setText("Template loaded as an unsaved workflow. Configure and test selectors before running.")
        self.accept()
