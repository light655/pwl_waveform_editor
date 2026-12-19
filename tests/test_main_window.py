import os
import sys
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from PySide6.QtCore import Qt, QEvent, QPoint, QPointF
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QDialog
import pyqtgraph as pg

from core.pwl_model import sciformat, sciprint
from ui.main_window import AddPointDialog, MainWindow, MovePointDialog

_app = QApplication.instance() or QApplication([])


class TestDragging(unittest.TestCase):
    """Simulate mouse drags by emitting the signal DraggableNode sends."""

    def make_window(self, xs, ys):
        w = MainWindow()
        w.waveform.node_x, w.waveform.node_y = list(xs), list(ys)
        w.redraw_all()
        return w

    def drag(self, w, index, x, y):
        """One complete drag gesture: a single mouse-move event, then release."""
        self.drag_events(w, index, [(x, y)])

    def drag_events(self, w, index, positions):
        """One drag gesture made of several mouse-move events."""
        for x, y in positions:
            w.points[index].positionChanged.emit(index, x, y)

    def assert_consistent(self, w):
        xs, ys = w.waveform.node_x, w.waveform.node_y
        for a, b in zip(xs, xs[1:]):
            self.assertLess(a, b, f"x values not strictly increasing: {xs}")
        self.assertEqual(len(w.points), len(xs))
        for i, node in enumerate(w.points):
            px, py = node.getData()
            self.assertEqual((float(px[0]), float(py[0])), (xs[i], ys[i]),
                             f"marker {i} does not match model point {i}")

    def test_normal_drag_updates_model_and_marker(self):
        w = self.make_window([0, 1, 2], [0, 5, 2])
        self.drag(w, 1, 1.5, 3.0)
        self.assertEqual((w.waveform.node_x[1], w.waveform.node_y[1]), (1.5, 3.0))
        self.assert_consistent(w)

    def test_drag_far_past_right_neighbour(self):
        w = self.make_window([0, 1, 2], [0, 5, 2])
        self.drag(w, 1, 5.0, 5.0)
        self.assert_consistent(w)

    def test_drag_far_past_left_neighbour(self):
        w = self.make_window([0, 1, 2], [0, 5, 2])
        self.drag(w, 1, -5.0, 5.0)
        self.assert_consistent(w)

    def test_drag_first_point_past_neighbour(self):
        w = self.make_window([0, 1, 2], [0, 5, 2])
        self.drag(w, 0, 5.0, 1.0)
        self.assert_consistent(w)

    def test_drag_last_point_past_neighbour(self):
        w = self.make_window([0, 1, 2], [0, 5, 2])
        self.drag(w, 2, -5.0, 1.0)
        self.assert_consistent(w)

    def test_repeated_drags_stay_consistent(self):
        w = self.make_window([0, 1, 2, 3], [0, 1, 2, 3])
        for x in (9.0, -9.0, 2.0, 0.0, 9.0):
            self.drag(w, 1, x, 4.0)
            self.assert_consistent(w)

    def test_long_drag_toward_neighbour_does_not_collapse(self):
        """Many mouse events in one drag must not squeeze the point onto its neighbour."""
        w = self.make_window([0, 1], [0, 1])
        gap = w.min_point_gap()
        self.drag_events(w, 1, [(-5.0, 1.0)] * 50)
        self.assertAlmostEqual(w.waveform.node_x[1], gap, places=12)
        self.assert_consistent(w)

    def test_drag_first_point_toward_neighbour_does_not_collapse(self):
        w = self.make_window([0, 1], [0, 1])
        gap = w.min_point_gap()
        self.drag_events(w, 0, [(5.0, 0.0)] * 50)
        self.assertAlmostEqual(w.waveform.node_x[0], 1.0 - gap, places=12)
        self.assert_consistent(w)

    def test_gap_is_a_power_of_ten_below_the_view_span(self):
        w = self.make_window([0, 1], [0, 1])
        for lo, hi, expected in [(-0.05, 1.05, 1e-3), (0, 0.9, 1e-4), (0, 1e-8, 1e-11),
                                 (0, 1e-3, 1e-6), (5, 5.5, 1e-4), (0, 1000, 1.0)]:
            w.plot_item.setXRange(lo, hi, padding=0)
            self.assertEqual(w.min_point_gap(), expected, f"view {lo}..{hi}")
            self.assertLessEqual(w.min_point_gap(), (hi - lo) / 1000)

    def test_point_stops_on_a_round_offset_from_its_neighbour(self):
        w = self.make_window([0, 1], [0, 1])
        self.drag_events(w, 1, [(-5.0, 1.0)] * 3)
        self.assertEqual(w.waveform.node_x[1], 1e-3)
        self.assertEqual(sciformat(w.waveform.node_x[1]), "1m")

    def test_gap_follows_zoom(self):
        """Zoomed in on a 10 ns window, points can sit tens of ps apart even in a 1 ms waveform."""
        w = self.make_window([0, 1e-3, 2e-3], [0, 1, 0])
        w.plot_item.setXRange(0, 1e-8, padding=0)
        self.drag_events(w, 1, [(-1.0, 1.0)] * 5)
        x = w.waveform.node_x[1]
        self.assertGreater(x, 0.0)
        self.assertLess(x, 1e-10)          # old rule (2e-6 of the span) allowed only 2 ns
        self.assertAlmostEqual(x, w.min_point_gap(), places=15)
        self.assert_consistent(w)

    def test_zoomed_out_squeezed_point_can_still_move(self):
        w = self.make_window([0, 1e-6, 2e-6, 1], [0, 1, 0, 0])
        self.drag_events(w, 1, [(0.0, 1.0)])
        x = w.waveform.node_x[1]
        self.assertGreater(x, 0.0)
        self.assertLess(x, 1e-6)
        self.assert_consistent(w)

    def test_point_closer_than_gap_is_not_pushed_away(self):
        w = self.make_window([0, 1e-9, 1], [0, 1, 0])   # 1 ns apart, zoomed out
        self.drag_events(w, 1, [(5e-10, 1.0)])
        self.assertEqual(w.waveform.node_x[1], 1e-9)
        self.drag_events(w, 1, [(0.5, 1.0)])             # moving away still works
        self.assertEqual(w.waveform.node_x[1], 0.5)
        self.assert_consistent(w)


class TestCoordinateBox(unittest.TestCase):
    def make_window(self, xs, ys):
        w = MainWindow()
        w.waveform.node_x, w.waveform.node_y = list(xs), list(ys)
        w.redraw_all()
        return w

    def test_short_text_for_ordinary_points(self):
        w = self.make_window([0, 1e-3, 1], [0, 2.5, 0])
        w.select_point(1)
        self.assertEqual(w.coord_box.text(), "X: 1m, Y: 2.5")

    def test_close_points_do_not_look_identical(self):
        w = self.make_window([0, 1.0, 1.0000001, 2], [0, 1, 1, 0])
        w.select_point(1)
        a = w.coord_box.text()
        w.select_point(2)
        b = w.coord_box.text()
        self.assertNotEqual(a, b)
        self.assertIn("1.0000001", b)

    def test_updates_while_dragging(self):
        w = self.make_window([0, 1, 2], [0, 1, 0])
        w.select_point(1)
        w.points[1].positionChanged.emit(1, 1.5, 0.5)
        self.assertEqual(w.coord_box.text(), "X: 1.5, Y: 500m")

    def test_export_is_plain_by_default_and_checkbox_opts_in(self):
        w = self.make_window([0, 1e-7], [0, 0.01])
        self.assertFalse(w.unit_checkbox.isChecked())
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "w.pwl")
            for checked, expected in [(False, "0,0\n1e-07,0.01\n"), (True, "0,0\n100n,10m\n")]:
                w.unit_checkbox.setChecked(checked)
                w.waveform.export_waveform(path)
                with open(path) as f:
                    self.assertEqual(f.read(), expected)
        # The on-screen label keeps multipliers either way.
        w.unit_checkbox.setChecked(False)
        w.select_point(1)
        self.assertEqual(w.coord_box.text(), "X: 100n, Y: 10m")


class TestErrorReporting(unittest.TestCase):
    """Problems the user must see in a dialog, not only on the console."""

    def test_failed_export_shows_a_warning(self):
        w = MainWindow()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "no_such_folder", "x.csv")
            with mock.patch("ui.main_window.QFileDialog.getSaveFileName", return_value=(path, "")), \
                    mock.patch("ui.main_window.QMessageBox.warning") as warning:
                w.export_waveform()
        warning.assert_called_once()

    def test_bad_input_shows_a_warning_and_keeps_the_dialog_open(self):
        for dialog_class in (AddPointDialog, MovePointDialog):
            dialog = dialog_class(MainWindow())
            dialog.x_input.setText("abc")
            dialog.y_input.setText("1")
            with mock.patch("ui.main_window.QMessageBox.warning") as warning:
                dialog.on_accept()
            warning.assert_called_once()
            self.assertNotEqual(dialog.result(), QDialog.Accepted)

    def test_last_point_cannot_be_removed(self):
        w = MainWindow()
        with mock.patch("ui.main_window.QMessageBox.warning") as warning:
            w.remove_selected_point()
        warning.assert_called_once()
        self.assertEqual(w.waveform.node_x, [0.0])

    def test_other_points_can_still_be_removed(self):
        w = MainWindow()
        w.waveform.add_point(1.0, 1.0)
        w.redraw_all()
        w.remove_selected_point()
        self.assertEqual(w.waveform.node_x, [1.0])


class TestImportFitsView(unittest.TestCase):
    def assert_fits(self, xs, ys):
        w = MainWindow()
        w.show()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.csv")
            with open(path, "w") as f:
                f.writelines(f"{x},{y}\n" for x, y in zip(xs, ys))
            with mock.patch("ui.main_window.QFileDialog.getOpenFileName", return_value=(path, "")):
                w.import_waveform()
        _app.processEvents()
        (x0, x1), (y0, y1) = w.plot_item.vb.viewRange()
        self.assertTrue(x0 <= min(xs) and max(xs) <= x1, (x0, x1))
        self.assertTrue(y0 <= min(ys) and max(ys) <= y1, (y0, y1))
        if len(xs) > 1:    # the data fills most of the view, not a sliver of it
            self.assertGreater((max(xs) - min(xs)) / (x1 - x0), 0.5)
        w.close()

    def test_short_timescale(self):
        self.assert_fits([0, 1e-7, 2e-7], [0, 5, 0])

    def test_long_timescale_and_large_values(self):
        self.assert_fits([0, 500, 1000], [-300, 300, 0])

    def test_flat_waveform(self):
        self.assert_fits([0, 1e-9], [3.3, 3.3])

    def test_single_point(self):
        self.assert_fits([1e-6], [12])


class _StubMouseEvent:
    """Just enough of a pyqtgraph mouse event for the ViewBox handlers."""
    def __init__(self, button=Qt.RightButton):
        self._button = button
        self.accepted = None

    def delta(self): return 120
    def pos(self): return QPointF(100, 100)
    def button(self): return self._button
    def accept(self): self.accepted = True
    def ignore(self): self.accepted = False


class TestMouseScaling(unittest.TestCase):
    def test_wheel_over_plot_area_does_not_zoom(self):
        w = MainWindow()
        vb = w.plot_item.vb
        before = vb.viewRange()
        ev = _StubMouseEvent()
        vb.wheelEvent(ev)
        self.assertTrue(ev.accepted)
        self.assertEqual(vb.viewRange(), before)

    def test_wheel_over_x_axis_zooms_only_x(self):
        w = MainWindow()
        vb = w.plot_item.vb
        (x0, y0) = vb.viewRange()
        vb.wheelEvent(_StubMouseEvent(), axis=0)
        x1, y1 = vb.viewRange()
        self.assertNotEqual(x1, x0)
        self.assertEqual(y1, y0)

    def test_wheel_over_y_axis_zooms_only_y(self):
        w = MainWindow()
        vb = w.plot_item.vb
        (x0, y0) = vb.viewRange()
        vb.wheelEvent(_StubMouseEvent(), axis=1)
        x1, y1 = vb.viewRange()
        self.assertEqual(x1, x0)
        self.assertNotEqual(y1, y0)

    def test_right_drag_over_plot_area_does_not_rescale(self):
        w = MainWindow()
        vb = w.plot_item.vb
        before = vb.viewRange()
        with mock.patch.object(pg.ViewBox, "mouseDragEvent") as stock:
            ev = _StubMouseEvent(Qt.RightButton)
            vb.mouseDragEvent(ev)
            self.assertTrue(ev.accepted)
            stock.assert_not_called()
        self.assertEqual(vb.viewRange(), before)

    def test_right_drag_over_an_axis_is_passed_to_pyqtgraph(self):
        w = MainWindow()
        vb = w.plot_item.vb
        with mock.patch.object(pg.ViewBox, "mouseDragEvent") as stock:
            for axis in (0, 1):
                ev = _StubMouseEvent(Qt.RightButton)
                vb.mouseDragEvent(ev, axis=axis)
            self.assertEqual(stock.call_count, 2)

    def test_left_drag_still_pans(self):
        w = MainWindow()
        vb = w.plot_item.vb
        with mock.patch.object(pg.ViewBox, "mouseDragEvent") as stock:
            vb.mouseDragEvent(_StubMouseEvent(Qt.LeftButton))
            stock.assert_called_once()

    def test_control_stock_viewbox_does_zoom_with_the_same_event(self):
        """Guards the tests above: the stub really would zoom a normal ViewBox."""
        vb = pg.ViewBox()
        vb.setXRange(0, 1, padding=0)
        vb.resize(600, 400)
        before = vb.viewRange()
        vb.wheelEvent(_StubMouseEvent())
        self.assertNotEqual(vb.viewRange(), before)


class TestRealMouseDrag(unittest.TestCase):
    """Drive the plot with real Qt mouse events rather than emitting signals."""

    def make_window(self):
        w = MainWindow()
        w.resize(900, 600)
        w.show()
        _app.processEvents()
        w.waveform.add_point(1, 1)
        w.redraw_all()
        _app.processEvents()
        self.addCleanup(w.close)
        return w

    def drag_end_point(self, w):
        vb, pw = w.plot_item.vb, w.plot_widget
        start = pw.mapFromScene(vb.mapViewToScene(
            QPointF(w.waveform.node_x[1], w.waveform.node_y[1])))

        def send(kind, pos, button, buttons):
            event = QMouseEvent(kind, QPointF(pos), QPointF(pw.viewport().mapToGlobal(pos)),
                                button, buttons, Qt.NoModifier)
            QApplication.sendEvent(pw.viewport(), event)
            _app.processEvents()
            time.sleep(0.02)   # pyqtgraph rate-limits mouse moves

        send(QEvent.MouseMove, start, Qt.NoButton, Qt.NoButton)
        send(QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton)
        for step in range(1, 6):
            end = start + QPoint(-15 * step, 8 * step)
            send(QEvent.MouseMove, end, Qt.NoButton, Qt.LeftButton)
        send(QEvent.MouseButtonRelease, end, Qt.LeftButton, Qt.NoButton)

    def assert_point_moved_and_view_did_not(self, w):
        before = w.plot_item.vb.viewRange()
        self.drag_end_point(w)
        self.assertLess(w.waveform.node_x[1], 0.95)
        self.assertEqual(w.plot_item.vb.viewRange(), before)

    def test_drag_moves_the_point_not_the_view(self):
        self.assert_point_moved_and_view_did_not(self.make_window())

    def test_drag_after_pressing_auto_button(self):
        w = self.make_window()
        w.plot_item.autoBtnClicked()
        _app.processEvents()   # let the view redraw before aiming at the point
        self.assert_point_moved_and_view_did_not(w)

    def test_auto_button_still_fits_the_data_once(self):
        w = self.make_window()
        w.plot_item.setXRange(10, 20, padding=0)
        w.plot_item.autoBtnClicked()
        (x_min, x_max), _ = w.plot_item.vb.viewRange()
        self.assertTrue(x_min <= 0 and x_max >= 1, (x_min, x_max))
        self.assertEqual(w.plot_item.vb.state["autoRange"], [False, False])

    def test_auto_on_one_axis_leaves_the_other_alone(self):
        w = self.make_window()
        vb = w.plot_item.vb
        w.plot_item.setXRange(10, 20, padding=0)
        w.plot_item.setYRange(10, 20, padding=0)
        vb.enableAutoRange(vb.YAxis, True)
        x_range, (y_min, y_max) = vb.viewRange()
        self.assertEqual(x_range, [10, 20])
        self.assertTrue(y_min <= 0 and y_max >= 1, (y_min, y_max))
        self.assertEqual(vb.state["autoRange"], [False, False])


if __name__ == "__main__":
    unittest.main()
