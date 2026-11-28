"""Offscreen Qt regression tests for the inspection dialog lifecycle."""
import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
try:
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from PySide6.QtCore import QTimer
    from universal_scraper_builder.gui.inspection_dialog import InspectionDialog
except ImportError:
    QApplication=None

@unittest.skipIf(QApplication is None,"PySide6 unavailable")
class InspectionDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_close_button_preserves_snapshots(self):
        snapshots={"A":{"method":"requests","length":3,"url":"https://example.org/","html":"abc"}}
        dialog=InspectionDialog(None,snapshots)
        close=next(b for b in dialog.findChildren(QPushButton) if b.text()=="Close")
        QTimer.singleShot(0,close.click)
        timed_out=[]
        watchdog=QTimer(dialog)
        watchdog.setSingleShot(True)
        def rescue():
            timed_out.append(True)
            QDialog.done(dialog,QDialog.Rejected)
        watchdog.timeout.connect(rescue)
        watchdog.start(1000)
        dialog.exec()
        watchdog.stop()
        self.assertFalse(timed_out,"Close button did not dismiss the dialog")
        self.assertFalse(dialog.isVisible())
        self.assertIn("A",snapshots)
        self.assertNotIn("done",InspectionDialog.__dict__)

    def test_close_during_inspection_defers_until_finished(self):
        from threading import Event
        dialog=InspectionDialog(None,{})
        started=Event()
        def inspect(cancel):
            started.set()
            cancel.wait(2)
            return {}
        dialog.start(inspect,(),lambda result:None)
        QTimer.singleShot(0,dialog.reject)
        dialog.exec()
        self.assertTrue(started.is_set())
        self.assertIsNone(dialog.thread)
        self.assertFalse(dialog.isVisible())
