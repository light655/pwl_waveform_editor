# Piece Wise Linear Waveform Editor

A simple GUI waveform editor for creating piece wise linear (PWL) waveforms for SPICE simulations.

The points on the PWL waveform can be dragged around or moved to specified coordinates.
The waveform can be saved in a CSV file.
SPICE unit multiplier prefix is supported.

For more information and a detailed usage guide, please visit [my website](https://light655.github.io/docs/pwl-waveform-editor/).

## Setup from source code

Clone the repository.
```
git clone https://github.com/light655/pwl_waveform_editor.git
cd pwl_waveform_editor
```

Install the required packages.
You may need a python virtual environment (`venv`) if you are on a recent version of Debian or Ubuntu.
```
pip3 install PySide6 pyqtgraph
```

Run the program.
```
python3 main.py
```

## Packaged application

This program is packaged as a standalone application with Nuitka.
If you do not have Python or the required packages on your device, you can download the packaged application on the release page.

## Usage

![](pwl_demo.gif)

### Hotkeys

- A - Add new point: type the coordinates of the new point.
- D - Remove selected point.
- M - Move selected point: type the coordinates of the new position of the point.

SPICE unit multiplier is supported when typing in the coordinates.

### Export

Exported files use plain numbers (for example `1e-07`) by default.
Tick "Export with unit multipliers" to write `100n` instead, but only for simulators that read them in data files:
ngspice 44.2's `filesource` (used by KiCad 9) silently produces a wrong waveform, while ngspice 47 (KiCad 10) reads them properly.

### Mouse

> [!IMPORTANT]
> **Changed in v0.1.1:** scrolling over the plot area **no longer zooms**.
> Scroll over the x or y axis to zoom that axis.
> Right-dragging on the plot area no longer rescales it either.

- Click on a point to select the point.
- Drag a point to move the point.
- Drag the canvas to move the canvas.
- Scroll over the x or y axis to zoom that axis only.

## Links

- Including a PWL file in Cadence Virtuoso ([Cadence community forums](https://community.cadence.com/cadence_technology_forums/f/custom-ic-design/35602/using-a-file-for-vpwlf-source))
- Including a PWL file in LTspice ([Analog Devices technical article](https://www.analog.com/en/resources/technical-articles/ltspice-importing-exporting-pwl-data.html))
- Including a PWL file in Ngspice/KiCad simulation ([my blog](https://light655.github.io/Blog/pwl_editor.html))