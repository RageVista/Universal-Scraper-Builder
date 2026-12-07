"""Qt palette and stylesheet for app-owned widgets."""
from PySide6.QtGui import QColor,QPalette,QFont,QPixmap,QPainter,QPen,QIcon
from PySide6.QtCore import Qt,QPointF
from PySide6.QtWidgets import QApplication,QProxyStyle,QStyle
from ..core.appearance import PRESETS,foreground

class ContrastStyle(QProxyStyle):
    """Draw checkbox indicators using palette roles, including actual check marks."""
    def drawPrimitive(self,element,option,painter,widget=None):
        if element != QStyle.PrimitiveElement.PE_IndicatorCheckBox:
            return super().drawPrimitive(element,option,painter,widget)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        enabled=bool(option.state & QStyle.StateFlag.State_Enabled)
        group=QPalette.ColorGroup.Active if enabled else QPalette.ColorGroup.Disabled
        palette=option.palette
        rect=option.rect.adjusted(1,1,-1,-1)
        checked=bool(option.state & QStyle.StateFlag.State_On)
        partial=bool(option.state & QStyle.StateFlag.State_NoChange)
        border=palette.color(group,QPalette.ColorRole.Mid)
        fill=palette.color(group,QPalette.ColorRole.Highlight if checked or partial else QPalette.ColorRole.Base)
        painter.setPen(QPen(border,1.5))
        painter.setBrush(fill)
        painter.drawRoundedRect(rect,2,2)
        if checked or partial:
            pen=QPen(palette.color(group,QPalette.ColorRole.HighlightedText),2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            x,y,w,h=rect.x(),rect.y(),rect.width(),rect.height()
            if partial:
                painter.drawLine(QPointF(x+w*.25,y+h*.5),QPointF(x+w*.75,y+h*.5))
            else:
                painter.drawLine(QPointF(x+w*.22,y+h*.52),QPointF(x+w*.43,y+h*.73))
                painter.drawLine(QPointF(x+w*.43,y+h*.73),QPointF(x+w*.79,y+h*.28))
        painter.restore()

def palette_for(colors):
    p=QPalette()
    roles=QPalette.ColorRole
    for role,key in ((roles.Window,"background"),(roles.Base,"panel"),
        (roles.AlternateBase,"background"),(roles.WindowText,"text"),(roles.Text,"text"),
        (roles.Button,"panel"),(roles.ButtonText,"text"),(roles.Mid,"border"),
        (roles.Highlight,"selection"),(roles.HighlightedText,"text"),
        (roles.ToolTipBase,"panel"),(roles.ToolTipText,"text"),(roles.Link,"accent")):
        p.setColor(role,QColor(colors[key]))
    for role in (roles.Text,roles.WindowText,roles.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled,role,QColor(colors["border"]))
    return p

def stylesheet(colors):
    b,p,t,r,a,s=(colors[k] for k in ("background","panel","text","border","accent","selection"))
    at=foreground(a)
    return f"""
QWidget {{ color: {t}; }}
QMainWindow, QDialog, QGroupBox {{ background-color: {b}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox,
QAbstractItemView {{ background-color: {p}; color: {t}; border: 1px solid {r}; selection-background-color: {s}; selection-color: {t}; }}
QAbstractItemView {{ alternate-background-color: {b}; }}
QHeaderView::section {{ background-color: {b}; color: {t}; border: 1px solid {r}; padding: 4px; }}
QPushButton {{ background-color: {p}; color: {t}; border: 1px solid {r}; border-radius: 3px; padding: 4px 8px; }}
QPushButton:hover {{ background-color: {s}; }}
QPushButton#mainNavigationButton:checked {{ background-color: {a}; color: {at}; border: 2px solid {a}; }}
QPushButton:pressed {{ background-color: {a}; color: {at}; }}
QPushButton:disabled {{ color: {r}; }}
QTabBar::tab:selected {{ background: {s}; color: {t}; }}
QTabBar::tab:!selected {{ background: {p}; color: {t}; }}
QGroupBox {{ border: 1px solid {r}; margin-top: 12px; padding-top: 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 8px; }}
QToolTip {{ background: {p}; color: {t}; border: 1px solid {r}; }}
"""

class AppearanceController:
    def __init__(self):
        self.app=QApplication.instance()
        self.original_palette=QPalette(self.app.palette())
        self.original_font=QFont(self.app.font())
        self.original_sheet=self.app.styleSheet()
        self.proxy=ContrastStyle()
        self.app.setStyle(self.proxy)

    def apply(self,prefs):
        font=QFont(self.original_font)
        font.setPointSize(prefs.font_size)
        self.app.setFont(font)
        if prefs.appearance_mode=="System":
            self.app.setStyleSheet(self.original_sheet)
            self.app.setPalette(self.original_palette)
            return
        colors=PRESETS.get(prefs.appearance_mode,prefs.appearance_colors)
        self.app.setPalette(palette_for(colors))
        self.app.setStyleSheet(self.original_sheet+"\n"+stylesheet(colors))
