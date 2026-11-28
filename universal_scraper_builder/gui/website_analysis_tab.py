"""Automatic analysis is isolated from extraction and runs off the GUI thread."""
from threading import Event
from PySide6.QtCore import QObject,QThread,Signal,Slot
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QPlainTextEdit,
    QTableWidget,QTableWidgetItem,QAbstractItemView,QHeaderView,QMessageBox)
from universal_scraper_builder.core.fetch import fetch,validate_url
from universal_scraper_builder.core.website_analysis import analyze_website
from universal_scraper_builder.core.field_discovery import suggest_fields,detect_pagination
from .suggestions_dialog import SuggestionsDialog
from .discovery_dialog import DiscoveryDialog
from .related_pages_dialog import RelatedPagesDialog, WorkflowProposalDialog
from universal_scraper_builder.core.related_pages import related_pages, sample_workflow
from universal_scraper_builder.core.media_discovery import detect_search_forms,discover_media

class AnalysisWorker(QObject):
    result=Signal(object)
    failed=Signal(str)
    captured=Signal(object)
    suggestions=Signal(object)
    discovery=Signal(object)
    related=Signal(object)
    proposal=Signal(object)
    finished=Signal()
    def __init__(self,url,mode,page=None,scope=None,discover=False,related=False,sample=None):
        super().__init__()
        self.url,self.mode,self.page=url,mode,page
        self.cancel=Event()
        self.scope=scope
        self.discover=discover
        self.related_mode=related
        self.sample=sample
    @Slot()
    def run(self):
        try:
            page=self.page or fetch(self.url,self.mode,cancel=self.cancel)
            if self.sample is not None:
                discovery,index=self.sample
                self.proposal.emit(sample_workflow(page,self.scope,discovery,index,self.cancel))
                return
            if self.related_mode:
                self.related.emit((self.scope,related_pages(page,self.scope,self.cancel)))
                return
            if self.discover:
                forms=detect_search_forms(page.html,page.url,self.cancel)
                media=discover_media(page.html,page.url,self.scope or '',self.cancel)
                if not self.cancel.is_set():
                    self.discovery.emit((forms,media))
                return
            if self.scope is not None:
                fields=suggest_fields(page.html,page.url,self.scope,self.cancel)
                pagination=detect_pagination(page.html,page.url,self.cancel)
                if not self.cancel.is_set():
                    self.suggestions.emit((self.scope,fields,pagination))
                return
            report=analyze_website(page.html,page.url,self.cancel)
            if not self.cancel.is_set():
                report["fetch_method"]=page.method
                report["status_code"]=page.status_code
                self.captured.emit(page)
                self.result.emit(report)
        except InterruptedError:
            self.failed.emit("Stopped")
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        finally:
            self.finished.emit()

class WebsiteAnalysisTab(QWidget):
    def __init__(self,main):
        super().__init__(main)
        self.main=main
        self.thread=None
        self.worker=None
        self.report=None
        self.page=None
        self.pending_suggestions=None
        self.pending_discovery=None
        self.pending_related=None
        self.pending_proposal=None
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Analyse the URL and fetch method above. Suggestions are heuristic; no links are followed automatically."))
        bar=QHBoxLayout()
        self.scan=QPushButton("Analyse Website")
        self.loaded=QPushButton("Analyse Loaded HTML")
        self.stop_btn=QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.scan.clicked.connect(lambda:self.start(False))
        self.loaded.clicked.connect(lambda:self.start(True))
        self.stop_btn.clicked.connect(self.stop)
        for b in (self.scan,self.loaded,self.stop_btn):
            bar.addWidget(b)
        layout.addLayout(bar)
        self.status=QLabel("Ready")
        layout.addWidget(self.status)
        self.summary=QPlainTextEdit()
        self.summary.setReadOnly(True)
        layout.addWidget(self.summary,1)
        layout.addWidget(QLabel("Repeated record candidates — ranked by structural and content evidence"))
        self.table=QTableWidget(0,6)
        self.table.setHorizontalHeaderLabels(["CSS selector","Matches","Score / 100","Structure %","Links %","Images %"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self.details)
        layout.addWidget(self.table,2)
        self.examples=QPlainTextEdit()
        self.examples.setReadOnly(True)
        layout.addWidget(self.examples,1)
        self.apply=QPushButton("Use Selected Record Container")
        self.apply.setEnabled(False)
        self.apply.clicked.connect(self.apply_container)
        layout.addWidget(self.apply)
        row=QHBoxLayout()
        self.detect=QPushButton('Detect Fields in Selected Container')
        self.detect_single=QPushButton('Detect Single-page Fields / Pagination')
        self.detect.clicked.connect(lambda:self.start_detection(False))
        self.detect_single.clicked.connect(lambda:self.start_detection(True))
        for b in (self.detect,self.detect_single):
            b.setEnabled(False)
            row.addWidget(b)
        layout.addLayout(row)
        self.discover=QPushButton('Detect Search Forms / Images / Galleries')
        self.discover.setEnabled(False)
        self.discover.clicked.connect(self.start_discovery)
        layout.addWidget(self.discover)
        self.related_btn=QPushButton('Discover Related Pages / Suggest Workflow')
        self.related_btn.setEnabled(False)
        self.related_btn.clicked.connect(self.start_related)
        layout.addWidget(self.related_btn)
    def start(self,loaded):
        if self.thread is not None or self.main.thread is not None or self.main.navigation.thread is not None or self.main.workflow_builder.thread is not None:
            self.status.setText("Another task is running")
            return
        try:
            url=validate_url(self.main.url.text())
            page=self.main.current_page if loaded else None
            if loaded and page is None:
                raise ValueError("Analyse a URL first to load HTML")
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.report=None
        self.page=None
        self.pending_suggestions=None
        self.detect.setEnabled(False)
        self.detect_single.setEnabled(False)
        self.table.setRowCount(0)
        self.summary.clear()
        self.examples.clear()
        self.apply.setEnabled(False)
        self.status.setText("Analysing website...")
        self.worker=AnalysisWorker(url,self.main.mode.currentText(),page)
        self.launch_worker()
    def launch_worker(self):
        self.thread=QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.result.connect(self.show_report)
        self.worker.captured.connect(self.store_page)
        self.worker.suggestions.connect(self.store_suggestions)
        self.worker.discovery.connect(self.store_discovery)
        self.worker.related.connect(self.store_related)
        self.worker.proposal.connect(self.store_proposal)
        self.related_btn.setEnabled(False)
        self.discover.setEnabled(False)
        self.worker.failed.connect(self.status.setText)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.done)
        self.thread.finished.connect(self.thread.deleteLater)
        self.scan.setEnabled(False)
        self.loaded.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.thread.start()
    @Slot(object)
    def store_page(self,page):
        self.page=page
    @Slot(object)
    def store_suggestions(self,result):
        self.pending_suggestions=result
    @Slot(object)
    def store_discovery(self,result):
        self.pending_discovery=result
    @Slot(object)
    def store_related(self,result):
        self.pending_related=result
    @Slot(object)
    def store_proposal(self,result):
        self.pending_proposal=result
    def start_related(self):
        if self.thread is not None or self.main.thread is not None or self.main.navigation.thread is not None or self.main.workflow_builder.thread is not None or self.page is None:
            return
        row=self.table.currentRow()
        if not 0<=row<len(self.report['candidates']):
            return
        scope=self.report['candidates'][row]['selector']
        self.pending_related=None
        self.pending_proposal=None
        self.worker=AnalysisWorker(self.page.url,self.page.method,self.page,scope,related=True)
        self.status.setText('Discovering related pages...')
        self.launch_worker()
    def start_discovery(self):
        if self.thread is not None or self.main.thread is not None or self.main.navigation.thread is not None or self.main.workflow_builder.thread is not None or self.page is None:
            return
        self.pending_discovery=None
        self.worker=AnalysisWorker(self.page.url,self.page.method,self.page,scope='',discover=True)
        self.status.setText('Detecting search forms and media references...')
        self.detect.setEnabled(False)
        self.detect_single.setEnabled(False)
        self.apply.setEnabled(False)
        self.launch_worker()
    def start_detection(self,single):
        if self.thread is not None or self.main.thread is not None or self.main.navigation.thread is not None or self.main.workflow_builder.thread is not None or self.page is None:
            return
        row=self.table.currentRow()
        if not single and not 0<=row<len(self.report['candidates']):
            return
        scope='' if single else self.report['candidates'][row]['selector']
        self.pending_suggestions=None
        self.worker=AnalysisWorker(self.page.url,self.page.method,self.page,scope)
        self.status.setText('Detecting fields and pagination...')
        self.detect.setEnabled(False)
        self.detect_single.setEnabled(False)
        self.apply.setEnabled(False)
        self.launch_worker()
    @Slot(object)
    def show_report(self,report):
        self.report=report
        self.summary.setPlainText("\n".join([f"URL: {report['url']}",f"Hostname: {report['hostname']}",f"Title: {report['title']}",f"Page type: {report['page_type']}",f"Fetch: {report['fetch_method']} | HTTP: {report['status_code']}",f"HTML characters: {report['html_chars']:,}",f"Internal links: {report['internal_links']} | External links: {report['external_links']}",f"Images: {report['images']} | Forms: {report['forms']} | Scripts: {report['scripts']}", "Headings: "+" | ".join(report["headings"]), *report["warnings"]]))
        self.table.setRowCount(len(report["candidates"]))
        for i,c in enumerate(report["candidates"]):
            for j,k in enumerate(("selector","count","score","structure_consistency","link_coverage","image_coverage")):
                self.table.setItem(i,j,QTableWidgetItem(str(c[k])))
        self.status.setText(f"Analysis complete: {len(report['candidates'])} candidates")
        if self.table.rowCount():
            self.table.selectRow(0)
    def details(self):
        row=self.table.currentRow()
        valid=self.report is not None and 0<=row<len(self.report["candidates"])
        self.apply.setEnabled(valid and self.thread is None)
        self.detect.setEnabled(valid and self.page is not None and self.thread is None)
        self.detect_single.setEnabled(self.page is not None and self.thread is None)
        self.discover.setEnabled(self.page is not None and self.thread is None)
        self.related_btn.setEnabled(valid and self.page is not None and self.thread is None)
        self.examples.setPlainText("\n".join(self.report["candidates"][row]["examples"]) if valid else "")
    def apply_container(self):
        if self.thread is not None or self.main.thread is not None or self.main.navigation.thread is not None or self.main.workflow_builder.thread is not None:
            return
        row=self.table.currentRow()
        if self.report is None or not 0<=row<len(self.report["candidates"]):
            return
        if self.main.url.text().strip()!=self.report["url"]:
            if QMessageBox.question(self,"Different URL","Use the analyzed page URL and selected container in the current editor?")!=QMessageBox.Yes:
                return
            self.main.url.setText(self.report["url"])
        self.main.mode.setCurrentText(self.report["fetch_method"])
        self.main.set_record_container(self.report["candidates"][row]["selector"])
        self.main.tabs.setCurrentIndex(1)
    def stop(self):
        if self.worker is not None:
            self.worker.cancel.set()
    @Slot()
    def done(self):
        self.worker=None
        self.thread=None
        self.scan.setEnabled(True)
        self.loaded.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.details()
        if self.pending_suggestions is not None:
            scope,fields,pagination=self.pending_suggestions
            self.pending_suggestions=None
            self.status.setText(f'Detected {len(fields)} fields and {len(pagination)} pagination candidates')
            SuggestionsDialog(self.main,self.report,scope,fields,pagination,self).exec()
        if self.pending_discovery is not None:
            forms,media=self.pending_discovery
            self.pending_discovery=None
            self.status.setText(f'Detected {len(forms)} search forms and {len(media)} media candidate groups')
            DiscoveryDialog(self.main,self.report,forms,media,self).exec()
        if self.pending_related is not None:
            scope,discovery=self.pending_related
            self.pending_related=None
            self.status.setText(f"Detected {len(discovery['groups'])} related URL groups")
            dialog=RelatedPagesDialog(discovery,self)
            if dialog.exec() and dialog.selected_index is not None:
                self.worker=AnalysisWorker(self.page.url,self.page.method,self.page,scope,sample=(discovery,dialog.selected_index))
                self.status.setText("Analysing selected sample...")
                self.launch_worker()
                return
        if self.pending_proposal is not None:
            proposal=self.pending_proposal
            self.pending_proposal=None
            self.status.setText("Workflow proposal ready")
            WorkflowProposalDialog(self.main,proposal,self).exec()
