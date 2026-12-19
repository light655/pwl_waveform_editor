import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow

_app = QApplication.instance() or QApplication([])


class TestDragging(unittest.TestCase):
    """Simulate mouse drags by emitting the signal DraggableNode sends."""

    def make_window(self, xs, ys):
        w = MainWindow()
        w.waveform.node_x, w.waveform.node_y = list(xs), list(ys)
        w.redraw_all()
        return w

    def drag(self, w, index, x, y):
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


if __name__ == "__main__":
    unittest.main()
