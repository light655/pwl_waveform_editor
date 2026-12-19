import math

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtGui import QAction
import pyqtgraph as pg

from core.pwl_model import sciparse, sciprint, sciformat, sciformat_distinct, PWLWaveform
from ui.draggable_nodes import DraggableNode
from ui.fixed_view_box import FixedScaleViewBox

# A dragged point may get this many orders of magnitude (powers of ten) closer
# to a neighbour than the visible x span.
MIN_POINT_GAP_ORDERS = 3


class MainWindow(QMainWindow):
    def __init__(self, verbose=False):
        super().__init__()
        self.setWindowTitle("Piece Wise Linear Waveform Editor")
        self.verbose = verbose

        self.waveform = PWLWaveform()

        # Application layout
        central_widget = QWidget()
        layout = QVBoxLayout(central_widget)
        self.setCentralWidget(central_widget)

        # Plotting area
        self.plot_widget = pg.PlotWidget(viewBox=FixedScaleViewBox())
        self.plot_widget.setBackground('w')
        self.plot_item = self.plot_widget.getPlotItem()
        self.plot_item.showGrid(x=True, y=True, alpha=0.3)
        self.plot_item.setXRange(-0.05, 1.05, padding=0)
        self.plot_item.setYRange(-1.2, 1.2, padding=0)
        layout.addWidget(self.plot_widget)

        # options and status bar
        bottom_layout = QHBoxLayout()

        # Export format: plain numbers unless ticked
        self.unit_checkbox = QCheckBox("Export with unit multipliers")
        self.unit_checkbox.setCheckable(True)
        self.unit_checkbox.setChecked(False)
        self.unit_checkbox.setToolTip(
            "e.g. 100n instead of 1e-07. ngspice 44.2 (KiCad 9) filesource misreads these.")
        self.unit_checkbox.stateChanged.connect(self.toggle_unit_multipliers)
        bottom_layout.addWidget(self.unit_checkbox)
        bottom_layout.addStretch()

        # Coordinate display
        self.coord_label = QLabel("Selected Point:")
        self.coord_box = QLineEdit()
        self.coord_box.setReadOnly(True)
        self.coord_box.setPlaceholderText("No point selected")
        self.coord_box.setFixedWidth(340)
        bottom_layout.addWidget(self.coord_label)
        bottom_layout.addWidget(self.coord_box)
        layout.addLayout(bottom_layout)

        # Menu bar
        self.menu_bar = self.menuBar()

        # File menu
        self.file_menu = self.menu_bar.addMenu("File")
        self.import_action = QAction("Import", self, shortcut="Ctrl+I", statusTip="Import waveform")
        self.import_action.triggered.connect(self.import_waveform)
        self.file_menu.addAction(self.import_action)
        # Export
        self.export_action = QAction("Export", self, shortcut="Ctrl+E", statusTip="Export waveform")
        self.export_action.triggered.connect(self.export_waveform)
        self.file_menu.addAction(self.export_action)

        # Edit menu
        self.edit_menu = self.menu_bar.addMenu("Edit")
        # Add point
        self.add_point_action = QAction("Add Point", self, shortcut="A", statusTip="Add a new point")
        self.add_point_action.triggered.connect(self.add_point)
        self.edit_menu.addAction(self.add_point_action)
        # Remove point
        self.remove_point_action = QAction("Remove Point", self, shortcut="D", statusTip="Remove selected point")
        self.remove_point_action.triggered.connect(self.remove_selected_point)
        self.edit_menu.addAction(self.remove_point_action)
        # Move point
        self.move_point_action = QAction("Move Point", self, shortcut="M", statusTip="Move selected point")
        self.move_point_action.triggered.connect(self.move_selected_point)
        self.edit_menu.addAction(self.move_point_action)

        self.points = []
        self.lines = []
        self.selected_index = None
        self.redraw_all()

    def min_point_gap(self):
        """Closest two points may be dragged together, in x units.

        A power of ten, MIN_POINT_GAP_ORDERS orders of magnitude below the
        visible x span (always at most span / 1000). It follows the timescale
        the user is looking at, and a point stopped by a neighbour lands on a
        round offset such as 1m or 100n.
        """
        (x_min, x_max), _ = self.plot_item.vb.viewRange()
        span = x_max - x_min
        if not span > 0 or not math.isfinite(span):
            return None
        return 10.0 ** math.floor(math.log10(span) - MIN_POINT_GAP_ORDERS)

    def select_point(self, index):
        """Select a point by index and display its coordinates."""
        if 0 <= index < len(self.waveform.node_x):
            self.selected_index = index
            x = self.waveform.node_x[index]
            y = self.waveform.node_y[index]
            self.print_coordinates(x, y)
            self.update_point_styles()

    def update_point_styles(self):
        """Visually highlight the selected point."""
        for i, node in enumerate(self.points):
            if i == self.selected_index:
                node.setPen(pg.mkPen('k', width=2))
                node.setBrush(pg.mkBrush(255, 200, 0, 255))
            else:
                node.setPen(pg.mkPen(None))
                node.setBrush(pg.mkBrush(255, 80, 80, 230))

    def toggle_unit_multipliers(self):
        """Choose whether exported files use unit multipliers."""
        self.waveform.use_unit_multipliers = self.unit_checkbox.isChecked()

    def print_coordinates(self, x, y):
        """Show the selected point's coordinates.

        X gets enough digits to tell it apart from the neighbouring points, so
        points that are very close together do not look identical.
        """
        xs = self.waveform.node_x
        i = self.selected_index
        neighbours = []
        if i is not None and 0 <= i < len(xs):
            neighbours = [xs[j] for j in (i - 1, i + 1) if 0 <= j < len(xs)]
        x_text = sciformat_distinct(x, neighbours)
        y_text = sciformat(y, digits=6)
        self.coord_box.setText(f"X: {x_text}, Y: {y_text}")

    def redraw_index(self, index, x, y):
        """Redraw the waveform based on updated control points."""

        if self.verbose:
            print(f"Redrawing index {index} to new position ({sciprint(x)}, {sciprint(y)})")

        # keep x strictly between the two neighbouring points to maintain order
        x = self.waveform.clamp_x(index, x, self.min_point_gap())

        # update the position of the point
        if self.waveform.update_point_position(index, x, y) != index:
            return
        self.points[index].setData([x], [y])

        # Update the lines connecting the points
        if index > 0:
            x0, y0 = self.waveform.node_x[index - 1], self.waveform.node_y[index - 1]
            x1, y1 = self.waveform.node_x[index], self.waveform.node_y[index]
            self.lines[index - 1].setData(x=[x0, x1], y=[y0, y1])
        if index < len(self.waveform.node_x) - 1:
            x0, y0 = self.waveform.node_x[index], self.waveform.node_y[index]
            x1, y1 = self.waveform.node_x[index + 1], self.waveform.node_y[index + 1]
            self.lines[index].setData(x=[x0, x1], y=[y0, y1])

        # Update coordinates in textbox if this is the selected point
        if index == self.selected_index:
            self.print_coordinates(x, y)

    def redraw_all(self):
        """Redraw the entire waveform based on all control points."""
        self.plot_widget.clear()
        self.points = []
        self.lines = []
        for idx, (x, y) in enumerate(zip(self.waveform.node_x, self.waveform.node_y)):
            node = DraggableNode(self, node_idx=idx)
            node.setData([x], [y])
            node.positionChanged.connect(self.redraw_index)
            node.nodeSelected.connect(self.select_point)
            self.points.append(node)
            self.plot_widget.addItem(node)

        if len(self.waveform.node_x) > 1:
            for i in range(len(self.waveform.node_x) - 1):
                x0, y0 = self.waveform.node_x[i], self.waveform.node_y[i]
                x1, y1 = self.waveform.node_x[i + 1], self.waveform.node_y[i + 1]
                line = pg.PlotCurveItem(x=[x0, x1], y=[y0, y1], pen=pg.mkPen('#00B4D8', width=2.5))
                self.plot_widget.addItem(line)
                self.lines.append(line)

        # Restore or initialize selection
        if len(self.waveform.node_x) > 0:
            if self.selected_index is None or self.selected_index >= len(self.waveform.node_x):
                self.select_point(0)
            else:
                self.select_point(self.selected_index)
        else:
            self.selected_index = None
            self.coord_box.clear()

    def import_waveform(self):
        """Import a piece wise linear waveform from a file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Waveform",
            "",
            "CSV Files (*.csv);;PWL Files (*.pwl);;Text Files (*.txt);;All Files (*)",
        )
        if not file_path:
            return

        try:
            self.waveform.import_waveform(file_path)
            self.selected_index = 0 if self.waveform.node_x else None
            self.redraw_all()
            # The new data may be on a completely different scale from the view.
            self.plot_item.vb.autoRange()
            if self.verbose:
                print(f"Imported waveform from {file_path}")

        except Exception as e:
            QMessageBox.warning(self, "Import failed", str(e))

    def export_waveform(self):
        """Export the piece wise linear waveform."""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Waveform",
            "",
            "CSV Files (*.csv);;PWL Files (*.pwl);;Text Files (*.txt);;All Files (*)",
        )
        if not file_path:
            return

        try:
            self.waveform.export_waveform(file_path)
        except OSError as e:
            QMessageBox.warning(self, "Export failed", str(e))

    def add_point(self):
        """Add a new point to the waveform."""
        dialog = AddPointDialog(self)
        if dialog.exec() == QDialog.Accepted:
            x, y = dialog.get_coordinates()
            index = self.waveform.add_point(x, y)
            if index is None:
                QMessageBox.warning(self, "Add point", "A point already exists at that x value.")
                return
            self.selected_index = index
            self.redraw_all()

            if self.verbose:
                print(f"Adding point at ({sciprint(x)}, {sciprint(y)})")

    def remove_selected_point(self):
        """Remove the currently selected point from the waveform."""
        if self.selected_index is not None and 0 <= self.selected_index < len(self.waveform.node_x):
            # An empty waveform would export as an empty file, which SPICE cannot use.
            if len(self.waveform.node_x) == 1:
                QMessageBox.warning(self, "Remove point", "The last point cannot be removed.")
                return
            removed_x = self.waveform.node_x[self.selected_index]
            removed_y = self.waveform.node_y[self.selected_index]
            del self.waveform.node_x[self.selected_index]
            del self.waveform.node_y[self.selected_index]
            if self.verbose:
                print(f"Removed point at ({sciprint(removed_x)}, {sciprint(removed_y)})")
            # Adjust selected index
            if self.selected_index >= len(self.waveform.node_x):
                self.selected_index = len(self.waveform.node_x) - 1
            self.redraw_all()
            
    def move_selected_point(self):
        """Move the currently selected point in the waveform."""
        if self.selected_index is None or not 0 <= self.selected_index < len(self.waveform.node_x):
            return

        dialog = MovePointDialog(self)
        if dialog.exec() == QDialog.Accepted:
            x, y = dialog.get_coordinates()
            index = self.waveform.move_point(self.selected_index, x, y)
            if index is None:
                QMessageBox.warning(self, "Move point", "Another point already exists at that x value.")
                return
            self.selected_index = index
            self.redraw_all()
            if self.verbose:
                print(f"Moving point to ({sciprint(x)}, {sciprint(y)})")

class AddPointDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Point")
        self.setMinimumWidth(300)
        layout = QVBoxLayout(self)

        # Input fields for x and y coordinates
        self.x_input = QLineEdit()
        self.x_input.setPlaceholderText("Enter x coordinate")
        self.x_input.returnPressed.connect(self.on_accept)
        layout.addWidget(self.x_input)

        self.y_input = QLineEdit()
        self.y_input.setPlaceholderText("Enter y coordinate")
        self.y_input.returnPressed.connect(self.on_accept)
        layout.addWidget(self.y_input)

        # Add button
        self.add_button = QPushButton("Add Point")
        self.add_button.clicked.connect(self.on_accept)
        layout.addWidget(self.add_button)

        self.x = None
        self.y = None

    def on_accept(self):
        """Handle validating input and accepting the dialog."""
        try:
            self.x = sciparse(self.x_input.text())
            self.y = sciparse(self.y_input.text())
            self.accept()
        except ValueError as e:
            QMessageBox.warning(self, "Invalid input", str(e))

    def get_coordinates(self):
        """Return the entered (x, y) coordinates."""
        return self.x, self.y


class MovePointDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Move Point")
        self.setMinimumWidth(300)
        layout = QVBoxLayout(self)

        # Input fields for x and y coordinates
        self.x_input = QLineEdit()
        self.x_input.setPlaceholderText("Enter x coordinate")
        self.x_input.returnPressed.connect(self.on_accept)
        layout.addWidget(self.x_input)

        self.y_input = QLineEdit()
        self.y_input.setPlaceholderText("Enter y coordinate")
        self.y_input.returnPressed.connect(self.on_accept)
        layout.addWidget(self.y_input)

        # Add button
        self.add_button = QPushButton("Move Point")
        self.add_button.clicked.connect(self.on_accept)
        layout.addWidget(self.add_button)

        self.x = None
        self.y = None

    def on_accept(self):
        """Handle validating input and accepting the dialog."""
        try:
            self.x = sciparse(self.x_input.text())
            self.y = sciparse(self.y_input.text())
            self.accept()
        except ValueError as e:
            QMessageBox.warning(self, "Invalid input", str(e))

    def get_coordinates(self):
        """Return the entered (x, y) coordinates."""
        return self.x, self.y