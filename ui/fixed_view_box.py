from PySide6.QtCore import Qt
import pyqtgraph as pg


class FixedScaleViewBox(pg.ViewBox):
    """A ViewBox that can be panned, but not zoomed or rescaled over the plot area.

    Over the plot area the mouse wheel and right-button drags (which would
    change both axes, and so the aspect ratio) are swallowed. Over an axis they
    still work and scale only that axis: pyqtgraph passes `axis` (0 = x,
    1 = y) when the event comes from an axis. Left-button drags still pan.
    """

    def wheelEvent(self, ev, axis=None):
        if axis is None:
            ev.accept()
            return
        super().wheelEvent(ev, axis)

    def mouseDragEvent(self, ev, axis=None):
        if axis is None and ev.button() == Qt.RightButton:
            ev.accept()
            return
        super().mouseDragEvent(ev, axis)
