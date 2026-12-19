import os
import sys
import tempfile
import unittest

# Ensure the project root is in sys.path when running this file directly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.pwl_model import PWLWaveform, sciparse, sciprint, sciformat, sciformat_distinct


class TestPWLWaveform(unittest.TestCase):
    """Unit tests for the PWLWaveform class, verifying point ordering and integrity."""

    def setUp(self):
        self.waveform = PWLWaveform()

    def assertPointsInOrder(self, waveform: PWLWaveform, strictly_increasing: bool = False):
        """Helper to assert that waveform points are ordered by x-coordinate,
        have matching lengths, and remain lists.
        """
        self.assertIsInstance(waveform.node_x, list, "node_x must be a list")
        self.assertIsInstance(waveform.node_y, list, "node_y must be a list")
        self.assertEqual(
            len(waveform.node_x),
            len(waveform.node_y),
            "node_x and node_y must have identical lengths",
        )

        for i in range(len(waveform.node_x) - 1):
            x_curr = waveform.node_x[i]
            x_next = waveform.node_x[i + 1]
            if strictly_increasing:
                self.assertLess(
                    x_curr,
                    x_next,
                    f"Points not strictly increasing at index {i}: {x_curr} >= {x_next}",
                )
            else:
                self.assertLessEqual(
                    x_curr,
                    x_next,
                    f"Points not sorted at index {i}: {x_curr} > {x_next}",
                )

    # -------------------------------------------------------------------------
    # Initial State Tests
    # -------------------------------------------------------------------------

    def test_initial_state(self):
        """Verify the waveform starts with ordered default points."""
        self.assertEqual(self.waveform.node_x, [0.0])
        self.assertEqual(self.waveform.node_y, [0.0])
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)

    # -------------------------------------------------------------------------
    # Add Point Tests
    # -------------------------------------------------------------------------

    def test_add_points_in_ascending_order(self):
        """Points added in ascending x order should remain sorted."""
        points_to_add = [(0.2, 0.5), (0.5, -0.3), (1.0, 1.0), (2.5, 0.0)]
        for x, y in points_to_add:
            self.waveform.add_point(x, y)
            self.assertPointsInOrder(self.waveform, strictly_increasing=True)

        expected_x = [0.0, 0.2, 0.5, 1.0, 2.5]
        expected_y = [0.0, 0.5, -0.3, 1.0, 0.0]
        self.assertEqual(self.waveform.node_x, expected_x)
        self.assertEqual(self.waveform.node_y, expected_y)

    def test_add_points_in_descending_order(self):
        """Points added with decreasing x values should be inserted in front and stay sorted."""
        points_to_add = [(-0.2, 0.4), (-0.5, -0.1), (-1.0, 0.9), (-2.5, -0.8)]
        for x, y in points_to_add:
            self.waveform.add_point(x, y)
            self.assertPointsInOrder(self.waveform, strictly_increasing=True)

        expected_x = [-2.5, -1.0, -0.5, -0.2, 0.0]
        expected_y = [-0.8, 0.9, -0.1, 0.4, 0.0]
        self.assertEqual(self.waveform.node_x, expected_x)
        self.assertEqual(self.waveform.node_y, expected_y)

    def test_add_points_in_random_order(self):
        """Points added in arbitrary / random order must always be sorted after each addition."""
        points_to_add = [
            (0.8, 0.8),
            (-0.4, -0.4),
            (0.3, 0.3),
            (1.5, 1.5),
            (-1.2, -1.2),
            (0.1, 0.1),
            (-0.05, -0.05),
        ]
        for x, y in points_to_add:
            self.waveform.add_point(x, y)
            self.assertPointsInOrder(self.waveform, strictly_increasing=True)

        # Check against Python's canonical sort
        expected = sorted([(0.0, 0.0)] + points_to_add, key=lambda p: p[0])
        expected_x = [p[0] for p in expected]
        expected_y = [p[1] for p in expected]
        self.assertEqual(self.waveform.node_x, expected_x)
        self.assertEqual(self.waveform.node_y, expected_y)

    def test_add_points_insert_between_existing(self):
        """Adding points strictly between existing neighbors preserves order and coordinate pairing."""
        self.waveform.add_point(1.0, 1.0)
        # Currently [0.0, 1.0]
        self.waveform.add_point(0.5, 0.5)
        # Currently [0.0, 0.5, 1.0]
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.0, 0.5, 1.0])
        self.assertEqual(self.waveform.node_y, [0.0, 0.5, 1.0])

        self.waveform.add_point(0.25, 0.25)
        self.waveform.add_point(0.75, 0.75)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.0, 0.25, 0.5, 0.75, 1.0])
        self.assertEqual(self.waveform.node_y, [0.0, 0.25, 0.5, 0.75, 1.0])

    def test_add_duplicate_point_does_not_break_order(self):
        """Attempting to add a duplicate point should not corrupt order or duplicate entries."""
        self.waveform.add_point(1.0, 1.0)
        initial_len = len(self.waveform.node_x)

        # Try adding existing x
        self.waveform.add_point(1.0, 99.0)
        self.assertEqual(len(self.waveform.node_x), initial_len)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)

    def test_add_point_to_empty_waveform(self):
        """Adding points after all existing points were removed should maintain sorted order."""
        self.waveform.remove_point(0)
        self.assertEqual(len(self.waveform.node_x), 0)

        self.waveform.add_point(0.5, 1.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.5])
        self.assertEqual(self.waveform.node_y, [1.0])

        self.waveform.add_point(0.2, 0.4)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.2, 0.5])

    # -------------------------------------------------------------------------
    # Update Point Tests
    # -------------------------------------------------------------------------

    def test_update_point_same_relative_order(self):
        """Updating a point within its bounds preserves sorted order and updates coordinates."""
        self.waveform.add_point(1.0, 1.0)
        self.waveform.add_point(2.0, 2.0)
        # points are [0.0, 1.0, 2.0]

        # Update point 1 x from 1.0 to 1.2 (still between 0.0 and 2.0)
        self.waveform.update_point_position(1, 1.2, 5.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.0, 1.2, 2.0])
        self.assertEqual(self.waveform.node_y, [0.0, 5.0, 2.0])

    def test_update_point_move_to_front(self):
        """Updating a point so its new x is less than all others reorders it to the front."""
        self.waveform.add_point(1.0, 10.0)
        self.waveform.add_point(2.0, 20.0)
        # points: [(0.0, 0.0), (1.0, 10.0), (2.0, 20.0)]

        # Move the last point (index 2) to x = -1.0, y = 99.0
        self.waveform.update_point_position(2, -1.0, 99.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [-1.0, 0.0, 1.0])
        self.assertEqual(self.waveform.node_y, [99.0, 0.0, 10.0])

    def test_update_point_move_to_back(self):
        """Updating a point so its new x is greater than all others reorders it to the back."""
        self.waveform.add_point(1.0, 10.0)
        self.waveform.add_point(2.0, 20.0)
        # points: [(0.0, 0.0), (1.0, 10.0), (2.0, 20.0)]

        # Move the first point (index 0) to x = 5.0, y = -50.0
        self.waveform.update_point_position(0, 5.0, -50.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [1.0, 2.0, 5.0])
        self.assertEqual(self.waveform.node_y, [10.0, 20.0, -50.0])

    def test_update_point_move_to_middle(self):
        """Updating a point to a position between existing points preserves sorted order."""
        self.waveform.add_point(1.0, 10.0)
        self.waveform.add_point(3.0, 30.0)
        self.waveform.add_point(4.0, 40.0)
        # points: [(0.0, 0.0), (1.0, 10.0), (3.0, 30.0), (4.0, 40.0)]

        # Move point at index 0 (x=0.0) to x = 2.0, y = 25.0
        self.waveform.update_point_position(0, 2.0, 25.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(self.waveform.node_y, [10.0, 25.0, 30.0, 40.0])

    def test_update_point_consecutive_updates(self):
        """Multiple consecutive updates maintain list type and sorted order throughout."""
        self.waveform.add_point(1.0, 1.0)
        self.waveform.add_point(2.0, 2.0)

        # Successive updates: ensure node_x and node_y stay lists and stay sorted
        self.waveform.update_point_position(0, 3.0, 30.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [1.0, 2.0, 3.0])

        self.waveform.update_point_position(1, 0.5, 5.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.5, 1.0, 3.0])

        self.waveform.update_point_position(2, -0.5, -5.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [-0.5, 0.5, 1.0])

    def test_update_point_invalid_index(self):
        """Updating with an out-of-bounds index does nothing and does not disrupt order."""
        self.waveform.add_point(1.0, 1.0)
        original_x = list(self.waveform.node_x)
        original_y = list(self.waveform.node_y)

        self.waveform.update_point_position(-1, 0.5, 0.5)
        self.waveform.update_point_position(10, 0.5, 0.5)
        self.assertEqual(self.waveform.node_x, original_x)
        self.assertEqual(self.waveform.node_y, original_y)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)

    # -------------------------------------------------------------------------
    # Remove Point Tests
    # -------------------------------------------------------------------------

    def test_remove_point_from_front(self):
        """Removing the first point keeps remaining points sorted."""
        self.waveform.add_point(1.0, 10.0)
        self.waveform.add_point(2.0, 20.0)
        # points: [0.0, 1.0, 2.0]

        self.waveform.remove_point(0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [1.0, 2.0])
        self.assertEqual(self.waveform.node_y, [10.0, 20.0])

    def test_remove_point_from_middle(self):
        """Removing a middle point keeps remaining points sorted."""
        self.waveform.add_point(1.0, 10.0)
        self.waveform.add_point(2.0, 20.0)
        # points: [0.0, 1.0, 2.0]

        self.waveform.remove_point(1)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.0, 2.0])
        self.assertEqual(self.waveform.node_y, [0.0, 20.0])

    def test_remove_point_from_back(self):
        """Removing the last point keeps remaining points sorted."""
        self.waveform.add_point(1.0, 10.0)
        self.waveform.add_point(2.0, 20.0)
        # points: [0.0, 1.0, 2.0]

        self.waveform.remove_point(2)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.0, 1.0])
        self.assertEqual(self.waveform.node_y, [0.0, 10.0])

    def test_remove_all_points(self):
        """Removing all points results in empty lists and does not raise errors."""
        self.waveform.remove_point(0)
        self.assertEqual(self.waveform.node_x, [])
        self.assertEqual(self.waveform.node_y, [])
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)

    def test_remove_point_invalid_index(self):
        """Removing with an out-of-bounds index does nothing and maintains order."""
        self.waveform.add_point(1.0, 1.0)
        original_x = list(self.waveform.node_x)
        original_y = list(self.waveform.node_y)

        self.waveform.remove_point(-1)
        self.waveform.remove_point(10)
        self.assertEqual(self.waveform.node_x, original_x)
        self.assertEqual(self.waveform.node_y, original_y)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)

    # -------------------------------------------------------------------------
    # Combined / Interleaved Operations Tests
    # -------------------------------------------------------------------------

    def test_interleaved_add_update_remove(self):
        """Interleaved add, update, and remove operations must maintain sorted order at every step."""
        # 1. Start with initial waveform [0.0]
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)

        # 2. Add multiple points
        for x, y in [(0.4, 4.0), (0.8, 8.0), (0.2, 2.0), (0.6, 6.0)]:
            self.waveform.add_point(x, y)
            self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        # Current x: [0.0, 0.2, 0.4, 0.6, 0.8]
        self.assertEqual(self.waveform.node_x, [0.0, 0.2, 0.4, 0.6, 0.8])

        # 3. Update point at index 0 from 0.0 to 0.5 (moves to middle)
        self.waveform.update_point_position(0, 0.5, 5.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.2, 0.4, 0.5, 0.6, 0.8])

        # 4. Remove a middle point (index 2: x=0.5)
        self.waveform.remove_point(2)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.2, 0.4, 0.6, 0.8])

        # 5. Add a point before everything (x = -0.1)
        self.waveform.add_point(-0.1, -1.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [-0.1, 0.2, 0.4, 0.6, 0.8])

        # 6. Update the last point (index 4: x=0.8) to x = 0.3 (moves to middle)
        self.waveform.update_point_position(4, 0.3, 3.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [-0.1, 0.2, 0.3, 0.4, 0.6])

        # 7. Remove the first point (x = -0.1)
        self.waveform.remove_point(0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)
        self.assertEqual(self.waveform.node_x, [0.2, 0.3, 0.4, 0.6])

        # 8. Add a point at the end (x = 1.0)
        self.waveform.add_point(1.0, 10.0)
        self.assertPointsInOrder(self.waveform, strictly_increasing=True)

class TestSciFunctions(unittest.TestCase):
    """Unit tests for sciparse and sciprint helper functions."""

    def test_sciparse_numbers(self):
        self.assertAlmostEqual(sciparse("0"), 0.0)
        self.assertAlmostEqual(sciparse("1.25"), 1.25)
        self.assertAlmostEqual(sciparse("-3.5"), -3.5)

    def test_sciparse_scientific_suffixes(self):
        self.assertAlmostEqual(sciparse("10p"), 10e-12)
        self.assertAlmostEqual(sciparse("2.5n"), 2.5e-9)
        self.assertAlmostEqual(sciparse("100u"), 100e-6)
        self.assertAlmostEqual(sciparse("5m"), 5e-3)
        self.assertAlmostEqual(sciparse("10k"), 10e3)
        self.assertAlmostEqual(sciparse("2M"), 2e6)
        self.assertAlmostEqual(sciparse("1G"), 1e9)

    def test_sciparse_invalid_inputs(self):
        with self.assertRaises(ValueError):
            sciparse("")
        with self.assertRaises(ValueError):
            sciparse("   ")
        with self.assertRaises(ValueError):
            sciparse("abc")
        with self.assertRaises(ValueError):
            sciparse("12xyz")

    def test_sciprint(self):
        self.assertEqual(sciprint(0), "0")
        self.assertEqual(sciprint(5e-13), "0.500p")
        self.assertEqual(sciprint(1.5e-9), "1.500n")
        self.assertEqual(sciprint(1.5e-6), "1.500u")
        self.assertEqual(sciprint(1.5e-3), "1.500m")
        self.assertEqual(sciprint(5.0), "5.000")
        self.assertEqual(sciprint(5000), "5.000k")
        self.assertEqual(sciprint(5000000), "5.000M")


class TestBugFixes(unittest.TestCase):
    def make(self, xs, ys):
        w = PWLWaveform()
        w.node_x, w.node_y = list(xs), list(ys)
        return w

    def test_add_point_returns_index_or_none(self):
        w = self.make([0, 1, 2], [0, 1, 2])
        self.assertEqual(w.add_point(1.5, 9), 2)
        self.assertIsNone(w.add_point(1.0, 5))
        self.assertEqual(w.node_x, [0, 1, 1.5, 2])

    def test_add_duplicate_to_single_point(self):
        w = PWLWaveform()
        self.assertIsNone(w.add_point(0.0, 5))
        self.assertEqual(w.node_x, [0.0])

    def test_move_point_keeps_point_on_collision(self):
        w = self.make([0, 1, 2], [0, 1, 2])
        self.assertIsNone(w.move_point(1, 2.0, 7))
        self.assertEqual((w.node_x, w.node_y), ([0, 1, 2], [0, 1, 2]))

    def test_move_point_reorders_and_returns_index(self):
        w = self.make([0, 1, 2], [0, 1, 2])
        self.assertEqual(w.move_point(0, 3, 9), 2)
        self.assertEqual((w.node_x, w.node_y), ([1, 2, 3], [1, 2, 9]))

    def test_move_point_to_own_x(self):
        w = self.make([0, 1, 2], [0, 1, 2])
        self.assertEqual(w.move_point(1, 1, 5), 1)
        self.assertEqual(w.node_y, [0, 5, 2])

    def test_move_point_invalid_index(self):
        w = self.make([0, 1], [0, 1])
        self.assertIsNone(w.move_point(5, 3, 3))

    def _import(self, text):
        w = PWLWaveform()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "w.pwl")
            with open(path, "w") as f:
                f.write(text)
            w.import_waveform(path)
        return w

    def test_import_flexible_format(self):
        w = self._import("* comment\n\n0 0\n1m, 2\n2m\t3\n; c\n")
        self.assertEqual(w.node_x, [0, 1e-3, 2e-3])
        self.assertEqual(w.node_y, [0, 2, 3])

    def test_import_invalid_leaves_waveform_untouched(self):
        for text in ["0,0\n0,1\n", "1,0\n0,1\n", "0,0\n1\n", "0,0\nx,1\n", ""]:
            w = PWLWaveform()
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "w.pwl")
                with open(path, "w") as f:
                    f.write(text)
                with self.assertRaises(ValueError, msg=repr(text)):
                    w.import_waveform(path)
            self.assertEqual((w.node_x, w.node_y), ([0.0], [0.0]))

    def test_import_missing_file(self):
        with self.assertRaises(ValueError):
            PWLWaveform().import_waveform("/nonexistent/file.csv")

    def test_sciparse_new_suffixes(self):
        self.assertAlmostEqual(sciparse("3f"), 3e-15)
        self.assertAlmostEqual(sciparse("2T"), 2e12)
        self.assertAlmostEqual(sciparse("4meg"), 4e6)
        self.assertAlmostEqual(sciparse("4MEG"), 4e6)
        self.assertAlmostEqual(sciparse("10ms"), 10e-3)
        self.assertAlmostEqual(sciparse("5V"), 5.0)
        self.assertAlmostEqual(sciparse("1e-3"), 1e-3)
        self.assertAlmostEqual(sciparse("1.5e3k"), 1.5e6)
        self.assertAlmostEqual(sciparse(".5u"), 0.5e-6)
        self.assertAlmostEqual(sciparse("-2.5m"), -2.5e-3)
        for bad in ["m", "1..2", "1kk", "1e", "--1"]:
            with self.assertRaises(ValueError, msg=bad):
                sciparse(bad)


class TestInputEdgeCases(unittest.TestCase):
    def test_sciparse_rejects_overflow(self):
        for text in ("1e999", "-1e999", "1e308T"):
            with self.assertRaises(ValueError, msg=text):
                sciparse(text)

    def test_import_accepts_utf8_byte_order_mark(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bom.csv")
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write("0,1\n1,2\n")
            waveform = PWLWaveform()
            waveform.import_waveform(path)
        self.assertEqual((waveform.node_x, waveform.node_y), ([0.0, 1.0], [1.0, 2.0]))


    def test_import_tolerates_non_utf8_comment(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ansi.csv")
            with open(path, "wb") as f:
                f.write(b"* 1\xb5s step\n0,0\n1,1\n")
            waveform = PWLWaveform()
            waveform.import_waveform(path)
        self.assertEqual(waveform.node_x, [0.0, 1.0])


class TestExport(unittest.TestCase):
    def roundtrip(self, xs, ys, use_multipliers=True):
        w = PWLWaveform()
        w.node_x, w.node_y = list(xs), list(ys)
        w.use_unit_multipliers = use_multipliers
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "w.pwl")
            w.export_waveform(path)
            with open(path) as f:
                text = f.read()
            back = PWLWaveform()
            back.import_waveform(path)
        return text, back

    def test_sciformat_values(self):
        self.assertEqual(sciformat(0), "0")
        self.assertEqual(sciformat(1), "1")
        self.assertEqual(sciformat(1.5e-9), "1.5n")
        self.assertEqual(sciformat(-2.5e-3), "-2.5m")
        self.assertEqual(sciformat(1e-3), "1m")
        self.assertEqual(sciformat(5e3), "5k")
        self.assertEqual(sciformat(3e-15), "3f")
        self.assertEqual(sciformat(2e12), "2T")

    def test_sciformat_mega_is_written_as_meg(self):
        # SPICE reads a bare "M" as milli.
        self.assertEqual(sciformat(5e6), "5meg")
        self.assertAlmostEqual(sciparse(sciformat(5e6)), 5e6)

    def test_sciformat_without_multipliers(self):
        self.assertEqual(sciformat(1.5e-9, use_multipliers=False), "1.5e-09")
        self.assertEqual(sciformat(0.25, use_multipliers=False), "0.25")

    def test_sciformat_keeps_close_values_distinct(self):
        self.assertNotEqual(sciformat(1.0004e-3), sciformat(1.0001e-3))
        self.assertNotEqual(sciformat(1.0), sciformat(1.0 + 1e-9))
        self.assertNotEqual(sciformat(1.0), sciformat(1.0 + 1e-10))

    def test_sciformat_tiny_and_huge(self):
        for v in (1e-20, 3.3e-17, 4.2e15, 7e20, -1e-18):
            self.assertAlmostEqual(sciparse(sciformat(v)) / v, 1.0, places=11)

    def test_roundtrip_preserves_precision(self):
        xs = [0.0, 1e-9, 1e-9 + 1e-15, 1.0004e-3, 1.0005e-3, 0.5, 1.0, 1.0 + 1e-9, 2e6]
        ys = [0.0, 1.0, -1.0, 3.3, 3.3000001, 1e-12, 12345.6789, 0.1, -5e-3]
        for use in (True, False):
            _, back = self.roundtrip(xs, ys, use)
            self.assertEqual(len(back.node_x), len(xs))
            for a, b in zip(xs + ys, back.node_x + back.node_y):
                if a == 0:
                    self.assertEqual(b, 0)
                else:
                    self.assertAlmostEqual(b / a, 1.0, places=11)

    def test_export_text_format(self):
        text, _ = self.roundtrip([0.0, 1e-3, 2.5e6], [0.0, 1.0, -0.5])
        self.assertEqual(text, "0,0\n1m,1\n2.5meg,-500m\n")

class TestScaleIndependentTolerance(unittest.TestCase):
    """Duplicate detection must not depend on the waveform's overall time span."""

    def make(self, xs):
        w = PWLWaveform()
        w.node_x, w.node_y = list(xs), [0.0] * len(xs)
        return w

    def test_nanosecond_edge_in_millisecond_waveform(self):
        w = self.make([0.0, 1e-3])
        self.assertEqual(w.add_point(1e-9, 1.0), 1)
        self.assertEqual(w.add_point(2e-9, 1.0), 2)
        self.assertEqual(w.node_x, [0.0, 1e-9, 2e-9, 1e-3])

    def test_picosecond_spacing_in_second_scale_waveform(self):
        w = self.make([0.0, 10.0])
        self.assertIsNotNone(w.add_point(1.0, 1.0))
        self.assertIsNotNone(w.add_point(1.0 + 1e-9, 1.0))

    def test_move_to_close_but_distinct_x(self):
        w = self.make([0.0, 1e-3, 2e-3])
        self.assertEqual(w.move_point(2, 1e-3 + 1e-9, 1.0), 2)

    def test_same_x_is_rejected_at_any_scale(self):
        for base in (1e-15, 1e-9, 1.0, 1e6, 1e12):
            w = self.make([0.0, base, 2 * base])
            self.assertIsNone(w.add_point(base, 1.0))
            self.assertIsNone(w.add_point(base * (1 + 1e-13), 1.0))

    def test_rejected_x_would_have_exported_identically(self):
        # The tolerance matches what the exporter can tell apart.
        for base in (1e-9, 1.0, 1e6):
            w = self.make([0.0, base])
            near = base * (1 + 1e-13)
            self.assertEqual(sciformat(base), sciformat(near))
            self.assertIsNone(w.add_point(near, 1.0))
            far = base * (1 + 1e-10)
            self.assertNotEqual(sciformat(base), sciformat(far))
            self.assertIsNotNone(w.add_point(far, 1.0))

    def test_offset_waveform(self):
        w = self.make([1e6, 1e6 + 1.0])
        self.assertIsNotNone(w.add_point(1e6 + 0.5, 1.0))
        self.assertIsNone(w.add_point(1e6 + 1e-6, 1.0))   # below export resolution

    def test_clamp_never_produces_a_duplicate(self):
        for pts in ([0.0, 1.0], [1e6, 1e6 + 1.0], [1e-9, 2e-9], [0.0, 1e-3, 2e-3]):
            w = self.make(pts)
            last = len(pts) - 1
            for i in (0, last):
                for target in (-1e9, 1e9):
                    w2 = self.make(pts)
                    x = w2.clamp_x(i, target)
                    self.assertEqual(w2.move_point(i, x, 0.0), i,
                                     f"{pts} index {i} target {target} -> {x}")


class TestSciformatDistinct(unittest.TestCase):
    def test_short_when_nothing_is_close(self):
        self.assertEqual(sciformat_distinct(1.5e-3, [0.0, 1.0]), "1.5m")
        self.assertEqual(sciformat_distinct(0.25, []), "250m")

    def test_adds_digits_to_separate_close_neighbours(self):
        text = sciformat_distinct(1.0000001, [1.0])
        self.assertNotEqual(text, sciformat(1.0, digits=4))
        self.assertEqual(text, "1.0000001")
        self.assertEqual(sciformat_distinct(1.0, [1.0000001]), "1")

    def test_close_on_both_sides(self):
        x = 5e-9
        near = [x - 1e-15, x + 2e-12]
        text = sciformat_distinct(x, near)
        for n in near:
            self.assertNotEqual(text, sciformat_distinct(n, [x]))
            self.assertNotEqual(sciparse(text), n)

    def test_without_multipliers(self):
        self.assertEqual(sciformat_distinct(1.5e-9, [0.0], use_multipliers=False), "1.5e-09")

    def test_digits_capped_at_export_precision(self):
        self.assertEqual(sciformat_distinct(1.0, [1.0]), "1")   # identical value, no infinite loop


class TestDragCollisions(unittest.TestCase):
    """update_point_position (used by mouse drags) must keep x strictly increasing."""

    def assert_strictly_increasing(self, w):
        for a, b in zip(w.node_x, w.node_x[1:]):
            self.assertLess(a, b, f"x values not strictly increasing: {w.node_x}")

    def make(self):
        w = PWLWaveform()
        w.node_x, w.node_y = [0.0, 1.0, 2.0], [0.0, 5.0, 2.0]
        return w

    def test_update_onto_right_neighbour_x(self):
        w = self.make()
        w.update_point_position(1, 2.0, 5.0)
        self.assert_strictly_increasing(w)
        self.assertEqual(len(w.node_x), 3)

    def test_update_onto_left_neighbour_x(self):
        w = self.make()
        w.update_point_position(1, 0.0, 5.0)
        self.assert_strictly_increasing(w)
        self.assertEqual(len(w.node_x), 3)

    def test_update_does_not_swap_y_values(self):
        w = self.make()
        w.update_point_position(1, 2.0, 5.0)
        # The other two points keep their own y values.
        self.assertEqual(w.node_y[0], 0.0)
        self.assertIn(2.0, w.node_y)
        self.assertIn(5.0, w.node_y)

    def test_clamp_x_stays_strictly_inside_neighbours(self):
        w = self.make()
        self.assertLess(w.clamp_x(1, 9.0), 2.0)
        self.assertGreater(w.clamp_x(1, 9.0), 1.0)
        self.assertGreater(w.clamp_x(1, -9.0), 0.0)
        self.assertEqual(w.clamp_x(1, 1.5), 1.5)

    def test_clamp_x_endpoints_and_single_point(self):
        w = self.make()
        self.assertEqual(w.clamp_x(0, -3.0), -3.0)      # first point may go left
        self.assertEqual(w.clamp_x(2, 7.0), 7.0)        # last point may go right
        self.assertLess(w.clamp_x(0, 9.0), 1.0)
        solo = PWLWaveform()
        self.assertEqual(solo.clamp_x(0, 4.0), 4.0)

    def test_clamp_x_uses_min_gap(self):
        w = self.make()
        self.assertAlmostEqual(w.clamp_x(1, 9.0, min_gap=0.1), 1.9)
        self.assertAlmostEqual(w.clamp_x(1, -9.0, min_gap=0.1), 0.1)
        self.assertAlmostEqual(w.clamp_x(0, 9.0, min_gap=0.1), 0.9)
        self.assertAlmostEqual(w.clamp_x(2, -9.0, min_gap=0.1), 1.1)

    def test_clamp_x_gap_can_be_tiny_at_any_scale(self):
        w = PWLWaveform()
        w.node_x, w.node_y = [0.0, 1e-3], [0.0, 0.0]
        self.assertAlmostEqual(w.clamp_x(1, -1.0, min_gap=5e-11), 5e-11, places=20)

    def test_clamp_x_gap_capped_between_close_neighbours(self):
        w = PWLWaveform()
        w.node_x, w.node_y = [0.0, 0.5, 1.0], [0.0] * 3
        x = w.clamp_x(1, 0.0, min_gap=10.0)       # absurdly large gap
        self.assertGreater(x, 0.0)
        self.assertLess(x, 0.5)
        self.assertAlmostEqual(x, 0.25)

    def test_clamp_x_does_not_push_close_point_away(self):
        w = PWLWaveform()
        w.node_x, w.node_y = [0.0, 0.01, 1.0], [0.0] * 3
        self.assertEqual(w.clamp_x(1, 0.0, min_gap=0.1), 0.01)   # cannot come closer
        self.assertEqual(w.clamp_x(1, 0.5, min_gap=0.1), 0.5)    # can move away

    def test_clamp_x_never_below_duplicate_tolerance(self):
        w = PWLWaveform()
        w.node_x, w.node_y = [1e6, 1e6 + 1.0], [0.0, 0.0]
        x = w.clamp_x(1, -1e9, min_gap=1e-12)
        self.assertEqual(w.move_point(1, x, 0.0), 1)

    def test_clamped_point_is_not_treated_as_duplicate(self):
        w = self.make()
        x = w.clamp_x(1, 9.0)
        self.assertEqual(w.update_point_position(1, x, 5.0), 1)
        self.assertEqual(w.node_x, [0.0, x, 2.0])

    def test_update_rejects_collision_without_changes(self):
        w = self.make()
        self.assertIsNone(w.update_point_position(1, 2.0, 5.0))
        self.assertEqual((w.node_x, w.node_y), ([0.0, 1.0, 2.0], [0.0, 5.0, 2.0]))


if __name__ == "__main__":
    unittest.main()
