import bisect
import math
import re


_SCI_PREFIXES = {'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, '%': 1e-2,
                 'k': 1e3, 'M': 1e6, 'G': 1e9, 'T': 1e12}
# number, optional multiplier ("meg" in any case, or one prefix character),
# optional trailing unit that SPICE ignores (e.g. the "s" in "10ms").
_SCI_RE = re.compile(
    r'^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)'
    r'(meg|MEG|Meg|[fpnumkMGT%])?'
    r'(?:s|S|V|A|Hz|hz|HZ)?$'
)


def sciparse(sci_str):
    """Parse a number with an optional SPICE-style multiplier suffix.

    Case matters for single letters as elsewhere in this app: 'm' is milli
    and 'M' is mega. 'meg' (any case) is also mega, as in SPICE.
    """
    text = str(sci_str).strip()
    if not text:
        raise ValueError("Empty input string")
    match = _SCI_RE.match(text)
    if match is None:
        raise ValueError(f"Invalid value: '{text}'")
    number, prefix = match.groups()
    value = float(number)
    if prefix is not None:
        value *= 1e6 if prefix.lower() == 'meg' else _SCI_PREFIXES[prefix]
    if not math.isfinite(value):
        raise ValueError(f"Value out of range: '{text}'")
    return value


def sciprint(val):
    mag = abs(val)

    if mag == 0:
        return "0"
    elif mag < 1e-9:
        return f"{val*1e12:.3f}p"
    elif mag < 1e-6:
        return f"{val*1e9:.3f}n"
    elif mag < 1e-3:
        return f"{val*1e6:.3f}u"
    elif mag < 1:
        return f"{val*1e3:.3f}m"
    elif mag < 1e3:
        return f"{val:.3f}"
    elif mag < 1e6:
        return f"{val/1e3:.3f}k"
    else:
        return f"{val/1e6:.3f}M"

# Significant digits written to files.
EXPORT_DIGITS = 12
# Two x values closer than this (relative to their magnitude) would export
# identically with EXPORT_DIGITS digits, so they count as the same point.
# It is independent of the waveform's overall time span, so a 1 ns edge in a
# 1 ms waveform is fine.
X_REL_TOL = 1e-11

# (scale, suffix) pairs for file output. SPICE reads "M" as milli, so mega is
# written as "meg" (sciparse accepts both).
_EXPORT_SCALES = [(1e12, 'T'), (1e9, 'G'), (1e6, 'meg'), (1e3, 'k'), (1.0, ''),
                  (1e-3, 'm'), (1e-6, 'u'), (1e-9, 'n'), (1e-12, 'p'), (1e-15, 'f')]


def sciformat(val, use_multipliers=True, digits=EXPORT_DIGITS):
    """Format a number for a SPICE file without losing precision.

    Unlike sciprint (a short label for the screen), this keeps `digits`
    significant digits and trims trailing zeros.
    """
    if val == 0:
        return "0"
    if not use_multipliers:
        return f"{val:.{digits}g}"
    mag = abs(val)
    scale, suffix = _EXPORT_SCALES[-1]
    for s, suf in _EXPORT_SCALES:
        if mag >= s:
            scale, suffix = s, suf
            break
    return f"{val / scale:.{digits}g}{suffix}"


def sciformat_distinct(val, others, use_multipliers=True, min_digits=4):
    """Format val with the fewest significant digits that differ from `others`.

    For on-screen labels: stays short ("1.5m") unless a neighbouring value is
    so close that it would read the same, then adds digits (up to
    EXPORT_DIGITS). Comparing the adjacent values is enough because rounding
    is monotonic.
    """
    for digits in range(min_digits, EXPORT_DIGITS + 1):
        text = sciformat(val, use_multipliers, digits)
        if all(text != sciformat(o, use_multipliers, digits) for o in others):
            return text
    return sciformat(val, use_multipliers)


class PWLWaveform:
    def __init__(self):
        # Initialize points for the piecewise linear waveform
        self.node_x = [0.0]
        self.node_y = [0.0]
        # Only affects exported files. Off by default: ngspice 44.2's
        # filesource (used by KiCad 9) misreads suffixes without any error,
        # while plain numbers were also read correctly by ngspice 47.
        self.use_unit_multipliers = False

    @staticmethod
    def _same_x(a, b):
        """True if a and b would be indistinguishable in an exported file."""
        return abs(a - b) <= X_REL_TOL * max(abs(a), abs(b))

    def _is_duplicate_x(self, x, ignore_index=None):
        """True if x coincides with an existing point (other than ignore_index)."""
        return any(self._same_x(v, x)
                   for i, v in enumerate(self.node_x) if i != ignore_index)

    def add_point(self, x, y):
        """Add a new point, keeping x sorted.

        Returns the index of the new point, or None if a point already
        exists at that x (the waveform is left unchanged).
        """
        if self._is_duplicate_x(x):
            return None
        index = bisect.bisect_left(self.node_x, x)
        self.node_x.insert(index, x)
        self.node_y.insert(index, y)
        return index

    def move_point(self, index, new_x, new_y):
        """Move a point to new coordinates, keeping x sorted.

        Returns the point's new index, or None (waveform unchanged) if the
        index is invalid or new_x collides with another point.
        """
        if not 0 <= index < len(self.node_x):
            return None
        if self._is_duplicate_x(new_x, ignore_index=index):
            return None
        del self.node_x[index]
        del self.node_y[index]
        return self.add_point(new_x, new_y)

    def x_range(self):
        """Distance between the first and last point."""
        return self.node_x[-1] - self.node_x[0] if self.node_x else 0.0

    def clamp_x(self, index, x, min_gap=None):
        """Limit x so point `index` stays strictly between its neighbours.

        Used while dragging. `min_gap` is how close the point may get to a
        neighbour, in x units; the GUI passes a few pixels converted with the
        current zoom, so it follows the timescale the user is working at. It
        is never less than twice the duplicate tolerance at the neighbour's
        magnitude, and between two neighbours it is capped at a quarter of
        their spacing so a squeezed point can still move. A point already
        closer than the gap to a neighbour is not pushed away, it just can't
        come closer. With no `min_gap`, 2e-6 of the x range is used.
        """
        n = len(self.node_x)
        if n < 2 or not 0 <= index < n:
            return x
        cur = self.node_x[index]
        if min_gap is None:
            min_gap = 2e-6 * self.x_range()
        lo, hi = float('-inf'), float('inf')
        if 0 < index < n - 1:
            min_gap = min(min_gap, (self.node_x[index + 1] - self.node_x[index - 1]) / 4)
        if index > 0:
            prev = self.node_x[index - 1]
            lo = min(prev + max(min_gap, 2 * X_REL_TOL * abs(prev)), cur)
        if index < n - 1:
            nxt = self.node_x[index + 1]
            hi = max(nxt - max(min_gap, 2 * X_REL_TOL * abs(nxt)), cur)
        return min(max(x, lo), hi)

    def update_point_position(self, index, new_x, new_y):
        """Move a point (re-sorting if needed). Same contract as move_point."""
        return self.move_point(index, new_x, new_y)

    def remove_point(self, index):
        if 0 <= index < len(self.node_x):
            self.node_x.pop(index)
            self.node_y.pop(index)

    def import_waveform(self, filename):
        """Import waveform data from a text file of "time value" pairs.

        Accepts comma, space or tab separated values, ignores blank lines and
        comment lines (starting with '*', ';' or '#'). The x values must be
        strictly increasing. The waveform is only replaced if the whole file
        is valid; otherwise ValueError is raised with the offending line.
        """
        new_x = []
        new_y = []
        try:
            # Undecodable bytes are replaced: harmless in a comment, and in a
            # data line they still fail to parse, with the line number.
            with open(filename, 'r', encoding='utf-8-sig', errors='replace') as f:
                for lineno, line in enumerate(f, start=1):
                    line = line.strip()
                    if not line or line[0] in '*;#':
                        continue
                    parts = [p for p in re.split(r'[,\s]+', line) if p]
                    if len(parts) != 2:
                        raise ValueError(f"line {lineno}: expected two values, got {len(parts)}")
                    try:
                        x, y = sciparse(parts[0]), sciparse(parts[1])
                    except ValueError as e:
                        raise ValueError(f"line {lineno}: {e}")
                    if new_x and x <= new_x[-1]:
                        raise ValueError(f"line {lineno}: x values must be strictly increasing")
                    new_x.append(x)
                    new_y.append(y)
            if not new_x:
                raise ValueError("no data points found")
        except (OSError, UnicodeDecodeError, ValueError) as e:
            raise ValueError(f"Error reading file '{filename}': {e}") from e

        self.node_x = new_x
        self.node_y = new_y

    def export_waveform(self, filename):
        """Export waveform data to a CSV file."""

        with open(filename, 'w') as f:
            for x, y in zip(self.node_x, self.node_y):
                f.write(f"{sciformat(x, self.use_unit_multipliers)},"
                        f"{sciformat(y, self.use_unit_multipliers)}\n")