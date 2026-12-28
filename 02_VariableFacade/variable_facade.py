#! python3
"""Variable rectangular facade - Rhino 8 Grasshopper, Script component.

Inputs  (Item Access)
    Width        overall facade width   (model units)
    Height       overall facade height  (model units)
    PanelWidth   base panel width,  available in expressions as W
    PanelHeight  base panel height, available in expressions as H
    WidthFunc    text expression for each panel width  (empty = W)
    HeightFunc   text expression for each row height   (empty = H)

Expression variables
    i   row number, 0 at the bottom
    j   column number, 0 at the left             (WidthFunc only)
    u   panel start position across, 0 to 1      (WidthFunc only)
    v   row start position up the facade, 0 to 1
    W, H, pi, sin, cos, tan, sqrt, exp, log, floor, ceil, abs, min, max

Outputs
    Panels       planar surfaces, one Data Tree branch per row
    Boundary     facade outline curve
    PanelCount   number of panels
    Report       row heights and panel widths

The facade stands in the world XZ plane with its lower left corner at the
origin and faces -Y. The last panel of each row, and the top row, are trimmed
to fit the facade.
"""
import math

import Rhino.Geometry as rg
import Grasshopper

TOLERANCE = 1e-6      # ignores floating point slivers
MIN_SIZE = 0.001      # smallest panel an expression may return
MAX_PANELS = 20000    # stops tiny sizes from freezing Grasshopper

MATH_NAMES = {name: getattr(math, name) for name in
              ("pi", "sin", "cos", "tan", "sqrt", "exp", "log", "floor", "ceil")}
MATH_NAMES.update({"abs": abs, "min": min, "max": max})


def make_function(expression, default, label):
    """Turn expression text into a function of the given variables."""
    text = (expression or "").strip() or default
    try:
        code = compile(text, label, "eval")
    except SyntaxError:
        raise ValueError("{} is not a valid expression: {}".format(label, text))

    def evaluate(**variables):
        names = dict(MATH_NAMES)
        names.update(variables)
        try:
            value = float(eval(code, {"__builtins__": {}}, names))
        except Exception as error:
            raise ValueError("{}: {}".format(label, error))
        if not MIN_SIZE <= value < float("inf"):   # also rejects NaN
            raise ValueError("{} returned {:.4g} at row {}. Sizes must be at least {}."
                             .format(label, value, variables["i"], MIN_SIZE))
        return value

    return evaluate


def divide(total, size_at):
    """Fill a length with spans; size_at(index, start) gives each nominal size."""
    spans = []
    start = 0.0
    while total - start > TOLERANCE:
        end = start + size_at(len(spans), start)
        if end >= total - TOLERANCE:
            end = total          # trim (or snap) the last span
        spans.append((start, end))
        start = end
        if len(spans) > MAX_PANELS:
            raise ValueError("More than {} divisions. Increase the sizes."
                             .format(MAX_PANELS))
    return spans


def generate_facade(width, height, panel_width, panel_height,
                    width_func=None, height_func=None):
    """Return (rows, boundary, report); rows is a list of lists of Breps."""
    values = {"Width": width, "Height": height,
              "PanelWidth": panel_width, "PanelHeight": panel_height}
    for name, value in values.items():
        if value is None or value <= TOLERANCE:
            raise ValueError("{} must be a number greater than zero.".format(name))

    width_at = make_function(width_func, "W", "WidthFunc")
    height_at = make_function(height_func, "H", "HeightFunc")
    base = {"W": panel_width, "H": panel_height}

    # Vertical plane: local X = world X, local Y = world Z
    plane = rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis)

    row_spans = divide(height, lambda i, z: height_at(i=i, v=z / height, **base))

    rows, lines, total = [], [], 0
    for i, (z0, z1) in enumerate(row_spans):
        columns = divide(width, lambda j, x: width_at(
            i=i, j=j, u=x / width, v=z0 / height, **base))
        total += len(columns)
        if total > MAX_PANELS:
            raise ValueError("More than {} panels. Increase the sizes."
                             .format(MAX_PANELS))
        rows.append([
            rg.PlaneSurface(plane, rg.Interval(x0, x1), rg.Interval(z0, z1)).ToBrep()
            for x0, x1 in columns])

        widths = [x1 - x0 for x0, x1 in columns]
        full = widths[:-1] or widths
        low, high = min(full), max(full)
        size = "{:.3f}".format(low)
        if high - low > TOLERANCE:
            size += " to {:.3f}".format(high)
        line = "Row {}: height {:.3f}, {} panels, width {}".format(
            i + 1, z1 - z0, len(columns), size)
        if not low - TOLERANCE <= widths[-1] <= high + TOLERANCE:
            line += ", last {:.3f}".format(widths[-1])
        lines.append(line)

    boundary = rg.Rectangle3d(
        plane, rg.Interval(0, width), rg.Interval(0, height)).ToNurbsCurve()
    report = "\n".join(["{} rows, {} panels".format(len(rows), total)] + lines)
    return rows, boundary, report


# --- Component outputs ------------------------------------------------------
# Rhino 8.1: with MarshalGuids on (the default), lists of Breps leave the
# component as generic objects that do not preview. Turn it off and solve once
# more, because the change only applies from the next solution.
try:
    component = getattr(ghenv.Component, "__implementation__", ghenv.Component)
except (NameError, AttributeError):   # not running inside a GH component
    component = None
if component is not None and component.MarshalGuids:
    component.MarshalGuids = False
    component.OnPingDocument().ScheduleSolution(
        5, lambda doc: component.ExpireSolution(False))

rows, Boundary, Report = generate_facade(
    Width, Height, PanelWidth, PanelHeight, WidthFunc, HeightFunc)

Panels = Grasshopper.DataTree[rg.Brep]()
for index, row in enumerate(rows):
    path = Grasshopper.Kernel.Data.GH_Path(index)
    for brep in row:
        Panels.Add(brep, path)
PanelCount = sum(len(row) for row in rows)
