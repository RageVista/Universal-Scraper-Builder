"""Two-row main navigation retaining the QTabWidget interface."""
from PySide6.QtWidgets import QWidget, QTabWidget, QGridLayout, QPushButton, QButtonGroup, QSizePolicy

class TwoRowTabs(QTabWidget):
    """Keep page indices and full tab names stable for existing callers."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.tabBar().hide()
        self.navigation = QWidget()
        self.grid = QGridLayout(self.navigation)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(3)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        self.currentChanged.connect(self.sync_selection)
        self.group.idClicked.connect(self.setCurrentIndex)

    def addTab(self, widget, label):
        index = super().addTab(widget, label)
        lines = {
            "HTML Inspector": "HTML\nInspector",
            "Selector Builder": "Selector\nBuilder",
            "Extraction Preview": "Extraction\nPreview",
            "Activity / Errors": "Activity /\nErrors",
            "Visual Inspector": "Visual\nInspector",
            "Workflow Builder": "Workflow\nBuilder",
            "Workflow Results": "Workflow\nResults",
            "Browser Navigation": "Browser\nNavigation",
            "Automatic Website Analysis": "Automatic Website\nAnalysis",
            "Integration / Export": "Integration /\nExport",
            "Website Following Process": "Website Following\nProcess",
        }
        button = QPushButton(lines.get(label, label))
        button.setObjectName("mainNavigationButton")
        button.setCheckable(True)
        button.setAccessibleName(label)
        button.setToolTip(label)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        button.setMinimumHeight(36)
        self.group.addButton(button, index)
        self.buttons.append(button)
        self.grid.addWidget(button, index // 7, index % 7)
        self.sync_selection(self.currentIndex())
        return index

    def setTabToolTip(self, index, text):
        super().setTabToolTip(index, text)
        if 0 <= index < len(self.buttons):
            self.buttons[index].setToolTip(self.tabText(index) + " — " + text)

    def sync_selection(self, index):
        button = self.group.button(index)
        if button is not None:
            button.setChecked(True)
