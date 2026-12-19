from PySide6.QtCore import Qt
import pyqtgraph as pg


class FixedScaleViewBox(pg.ViewBox):
    """A ViewBox that can be panned, but not zoomed or rescaled over the plot area.

    Over the plot area the mouse wheel and right-button drags (which would
    change both axes, and so the aspect ratio) are swallowed. Over an axis they
    still work and scale only that axis: pyqtgraph passes `axis` (0 = x,
    1 = y) when the event comes from an axis. Left-button drags still pan.

    Continuous auto-range is never switched on. With it, the view refits on
    every change, so a dragged end point stays put on screen while the grid
    moves. pyqtgraph's "A" button and the menu's "Auto" options fit the data
    once instead.
    """

    def enableAutoRange(self, axis=None, enable=True, x=None, y=None):
        if x is None and y is None:
            want_x = bool(enable) and axis in (None, self.XAxis, self.XYAxes, "x", "xy")
            want_y = bool(enable) and axis in (None, self.YAxis, self.XYAxes, "y", "xy")
        else:
            want_x, want_y = bool(x), bool(y)
        if not (want_x or want_y):
            super().enableAutoRange(axis, enable, x, y)   # switching it off
            return
        x_before, y_before = self.viewRange()
        self.autoRange()
        if not want_x:
            self.setXRange(*x_before, padding=0)
        if not want_y:
            self.setYRange(*y_before, padding=0)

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
