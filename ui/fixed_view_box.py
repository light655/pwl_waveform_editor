from PySide6.QtCore import Qt
import pyqtgraph as pg


class FixedScaleViewBox(pg.ViewBox):
    """A ViewBox that can be panned but not zoomed or rescaled with the mouse.

    The mouse wheel (also over an axis) and right-button drags (also over an
    axis) normally scale the view; both are swallowed here. Left-button drags
    still pan. The view can still be changed from code with setXRange etc.
    """

    def wheelEvent(self, ev, axis=None):
        ev.accept()

    def mouseDragEvent(self, ev, axis=None):
        if ev.button() == Qt.RightButton:
            ev.accept()
            return
        super().mouseDragEvent(ev, axis)
