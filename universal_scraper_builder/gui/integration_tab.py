"""Local mapping editor; no fetching, installation or database writes."""
import json
from pathlib import Path
from copy import deepcopy
from urllib.parse import urlsplit
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTableWidget, QTableWidgetItem, QComboBox, QPlainTextEdit,
    QHeaderView, QAbstractItemView, QFileDialog, QMessageBox)
from ..core.integration_manifest import manifest_from_workflow, validate_manifest, dumps_manifest
from ..core.integration_mapping import DESTINATIONS, project_records
from ..core.integration_compatibility import assess_compatibility, format_assessment
from ..core.integration_package import build_package, read_package, MAX_ARCHIVE_BYTES
from ..core.integration_review import review_draft

class IntegrationTab(QWidget):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.snapshot = None
        self.source_stages = None
        self.rows = []
        layout = QVBoxLayout(self)
        note = QLabel("Map generic catalogue fields from the current workflow. Local draft preview/export only; no network requests, downloads, registration or database changes.")
        note.setWordWrap(True)
        layout.addWidget(note)
        top = QHBoxLayout()
        self.name = QLineEdit()
        self.domain = QLineEdit()
        self.domain.setReadOnly(True)
        for label, widget in [("Name", self.name), ("Domain", self.domain)]:
            top.addWidget(QLabel(label))
            top.addWidget(widget)
        load = QPushButton("Load Current Workflow")
        load.clicked.connect(self.load_current)
        top.addWidget(load)
        layout.addLayout(top)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Stage", "Destination", "Source field"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table, 2)
        actions = QHBoxLayout()
        for label, method in [("Preview Manifest", self.preview_manifest), ("Preview Existing Results", self.preview_results), ("Validate Compatibility", self.validate_compatibility), ("Clear Mapping", self.clear_mapping)]:
            button = QPushButton(label)
            button.clicked.connect(method)
            actions.addWidget(button)
        layout.addLayout(actions)
        packages = QHBoxLayout()
        for label, method in [("Export Integration Package", self.export_package), ("Inspect Integration Package", self.inspect_package), ("Review Package (Simulation)", self.review_package)]:
            button = QPushButton(label)
            button.clicked.connect(method)
            packages.addWidget(button)
        packages.addStretch(1)
        layout.addLayout(packages)
        self.status = QLabel("Load a compatible current workflow to begin.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview, 3)
        self.name.textChanged.connect(self.invalidate_preview)

    def invalidate_preview(self, *_):
        self.preview.clear()

    def load_current(self):
        self.snapshot = None
        self.source_stages = None
        self.rows.clear()
        self.table.setRowCount(0)
        self.preview.clear()
        self.name.clear()
        self.domain.clear()
        try:
            builder = self.main.workflow_builder
            if builder.editing_id is not None or builder.thread is not None:
                raise ValueError("Finish workflow execution or stage editing first")
            stages = deepcopy(builder.stages)
            root = next((s for s in stages if s.enabled), None)
            if root is None:
                raise ValueError("No enabled workflow stages")
            name = builder.workflow_name.text().strip() or "Integration"
            domain = urlsplit(root.config.start_url).hostname or ""
            manifest = manifest_from_workflow(name, domain, stages)
            self.snapshot = manifest
            self.source_stages = stages
            self.name.setText(name)
            self.domain.setText(domain)
            for stage in manifest["workflow"]["stages"]:
                for target in DESTINATIONS:
                    i = self.table.rowCount()
                    self.table.insertRow(i)
                    self.table.setItem(i, 0, QTableWidgetItem(stage["name"]))
                    self.table.setItem(i, 1, QTableWidgetItem(target))
                    combo = QComboBox()
                    combo.addItem("Not mapped", "")
                    if target == "reference_urls":
                        combo.addItem("Record page URL", "$page_url")
                    for field, rule in stage["config"]["selectors"].items():
                        if field == "next_page":
                            continue
                        kind = rule.get("value_type", "auto") if isinstance(rule, dict) else "auto"
                        is_url = kind == "url" or (kind == "auto" and field in ("profile_urls", "gallery_urls", "image_urls"))
                        if (target == "reference_urls") == is_url:
                            combo.addItem(field, field)
                    combo.currentIndexChanged.connect(self.invalidate_preview)
                    self.table.setCellWidget(i, 2, combo)
                    self.rows.append((stage["id"], target, combo))
            self.status.setText("Workflow snapshot loaded. Choose explicit source fields.")
        except (ValueError, TypeError) as exc:
            self.status.setText(str(exc))

    def current_manifest(self):
        if self.snapshot is None:
            raise ValueError("Load a compatible workflow first")
        builder = self.main.workflow_builder
        if builder.thread is not None or builder.editing_id is not None or builder.stages != self.source_stages:
            raise ValueError("Workflow changed or busy. Reload snapshot.")
        data = deepcopy(self.snapshot)
        data["name"] = self.name.text().strip()
        for sid, target, combo in self.rows:
            source = combo.currentData()
            if source:
                data["mapping"].setdefault(sid, {})[target] = source
        return validate_manifest(data)

    def preview_manifest(self):
        self.preview.clear()
        try:
            self.preview.setPlainText(dumps_manifest(self.current_manifest()))
            self.status.setText("Manifest structurally valid. Not registered or executable.")
        except ValueError as exc:
            self.status.setText(str(exc))

    def preview_results(self):
        self.preview.clear()
        try:
            data = self.current_manifest()
            builder = self.main.workflow_builder
            if builder.report_stage_snapshot != self.source_stages:
                raise ValueError("Run the selected workflow before previewing its results.")
            rows = project_records(data, builder.report)
            self.preview.setPlainText(json.dumps(rows, ensure_ascii=False, indent=2))
            self.status.setText(f"{len(rows)} records projected. Review warnings; nothing imported.")
        except ValueError as exc:
            self.status.setText(str(exc))

    def validate_compatibility(self):
        self.preview.clear()
        try:
            data = self.current_manifest()
        except ValueError as exc:
            self.status.setText("Draft not ready: " + str(exc))
            return
        builder = self.main.workflow_builder
        result = assess_compatibility(data, builder.report,
            provenance_matches=builder.report_stage_snapshot == self.source_stages)
        self.preview.setPlainText(format_assessment(result))
        self.status.setText("Draft ready for review" if result["draft_ready"] else "Draft not ready; review compatibility checks.")

    def export_package(self):
        self.preview.clear()
        try:
            data = self.current_manifest()
            builder = self.main.workflow_builder
            matches = builder.report_stage_snapshot == self.source_stages
            result = assess_compatibility(data, builder.report, provenance_matches=matches)
            self.preview.setPlainText(format_assessment(result))
            if not result["draft_ready"]:
                raise ValueError("Draft not ready; resolve compatibility checks before export.")
            if result["counts"]["warning"] and QMessageBox.question(
                    self, "Review warnings", "Compatibility warnings remain. Export draft anyway?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                self.status.setText("Export cancelled.")
                return
            path, _ = QFileDialog.getSaveFileName(self, "Export integration draft",
                self.main.default_export_path("workflow.integration.zip"), "Integration ZIP (*.zip)")
            if not path:
                self.status.setText("Export cancelled.")
                return
            # Recompute using current inputs after the modal dialog.
            data = self.current_manifest()
            builder = self.main.workflow_builder
            raw = build_package(data, builder.report,
                provenance_matches=builder.report_stage_snapshot == self.source_stages)
            destination = Path(path)
            if destination.suffix.lower() != ".zip":
                destination = destination.with_name(destination.name + ".zip")
            # Never silently overwrite, including a suffix-adjusted path.
            with destination.open("xb") as stream:
                stream.write(raw)
            self.status.setText("Integration draft exported. Not installed or registered.")
        except (ValueError, OSError) as exc:
            self.status.setText(str(exc))

    def inspect_package(self):
        path, _ = QFileDialog.getOpenFileName(self, "Inspect integration draft", "", "Integration ZIP (*.zip)")
        if not path:
            return
        self.preview.clear()
        try:
            data = read_package(path)
            self.preview.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))
            self.status.setText("Package integrity verified; producer claims are untrusted. Nothing installed.")
        except (ValueError, OSError) as exc:
            self.status.setText("Package rejected: " + str(exc))

    def review_package(self):
        path, _ = QFileDialog.getOpenFileName(self, "Review draft package (simulation)", "", "Integration ZIP (*.zip)")
        if not path:
            return
        self.preview.clear()
        try:
            with Path(path).open("rb") as stream:
                raw = stream.read(MAX_ARCHIVE_BYTES + 1)
            result = review_draft(raw)
            self.preview.setPlainText(json.dumps(result, ensure_ascii=False, indent=2))
            self.status.setText("Review only. No consumer inventory supplied; registration and execution disabled.")
        except (ValueError, OSError) as exc:
            self.status.setText("Package rejected: " + str(exc))

    def clear_mapping(self):
        for _, _, combo in self.rows:
            combo.setCurrentIndex(0)
        self.preview.clear()
        self.status.setText("Mapping cleared.")
