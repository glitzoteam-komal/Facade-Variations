#! python3
"""Parametric rectangular facade - Rhino 8 Grasshopper, Python 3 Script component.

Inputs  (Item Access, type hint float)
    Width        overall facade width   (model units)
    Height       overall facade height  (model units)
    PanelWidth   nominal panel width    (model units)
    PanelHeight  nominal panel height   (model units)

Outputs
    Panels       one planar surface per panel, row by row from the bottom left
    Boundary     facade outline curve
    PanelCount   number of panels
    Report       grid summary, including any trimmed edge panels

The facade stands in the world XZ plane with its lower left corner at the
origin and faces -Y (the Front view). If a dimension is not an exact multiple
of the panel size, the last column / top row is trimmed to fit.
"""
import math

import Rhino.Geometry as rg

TOLERANCE = 1e-6      # ignores floating point slivers, e.g. 3.6 / 1.2
MAX_PANELS = 20000    # stops a very small slider value from freezing Grasshopper


def divide(total, module):
    """Split a length into (start, end) spans of size `module`.

    Any remainder becomes a final, shorter span.
    """
    full = int(math.floor((total + TOLERANCE) / module))
    edges = [i * module for i in range(full + 1)]
    if total - edges[-1] > TOLERANCE:
        edges.append(total)      # trimmed remainder
    else:
        edges[-1] = total        # snap the last edge to the exact size
    return list(zip(edges[:-1], edges[1:]))


def generate_facade(width, height, panel_width, panel_height):
    """Return (panels, boundary, report) for a rectangular panel grid."""
    values = {
        "Width": width,
        "Height": height,
        "PanelWidth": panel_width,
        "PanelHeight": panel_height,
    }
    for name, value in values.items():
        if value is None or value <= TOLERANCE:
            raise ValueError("{} must be a number greater than zero.".format(name))

    estimate = math.ceil(width / panel_width) * math.ceil(height / panel_height)
    if estimate > MAX_PANELS:
        raise ValueError(
            "About {} panels requested (limit {}). Increase the panel size."
            .format(estimate, MAX_PANELS))

    columns = divide(width, panel_width)
    rows = divide(height, panel_height)

    # Vertical plane: local X = world X, local Y = world Z
    plane = rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis)

    panels = []
    for z0, z1 in rows:
        for x0, x1 in columns:
            surface = rg.PlaneSurface(plane, rg.Interval(x0, x1), rg.Interval(z0, z1))
            panels.append(surface.ToBrep())

    boundary = rg.Rectangle3d(
        plane, rg.Interval(0, width), rg.Interval(0, height)).ToNurbsCurve()

    report = "{} columns x {} rows = {} panels".format(
        len(columns), len(rows), len(panels))
    last_width = columns[-1][1] - columns[-1][0]
    last_height = rows[-1][1] - rows[-1][0]
    if abs(last_width - panel_width) > TOLERANCE:
        report += "\nLast column trimmed to {:.3f}".format(last_width)
    if abs(last_height - panel_height) > TOLERANCE:
        report += "\nTop row trimmed to {:.3f}".format(last_height)

    return panels, boundary, report


# --- Component outputs ------------------------------------------------------
# Rhino 8.1: with MarshalGuids on (the default), a list of Breps leaves the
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

Panels,Boundary, Report = generate_facade(Width, Height, PanelWidth, PanelHeight)
PanelCount = len(Panels)
