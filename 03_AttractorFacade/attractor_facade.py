#! python3
"""Attractor facade - Rhino 8 Grasshopper, Script component.

Variable rectangular panels with circular openings whose radius depends on the
distance from each panel centre to an attractor point.

Inputs  (Item Access)
    Width, Height          facade size in METRES
    PanelWidth             base panel width in metres,  W in expressions
    PanelHeight            base panel height in metres, H in expressions
    WidthFunc, HeightFunc  size expressions in metres (empty = W / H)
    Attractor              point, in Rhino model units
    RadiusMin, RadiusMax   opening radius range in MILLIMETRES (50 to 500)
    EdgeMargin             smallest rim around an opening, in mm
    Invert                 False: small openings near the attractor
                           True:  large openings near the attractor

Expression variables
    i row, j column, u position across 0-1, v position up 0-1,
    W, H, pi, sin, cos, tan, sqrt, exp, log, floor, ceil, abs, min, max

Outputs  (Panels, Openings, Centres, Distances, Radii: one branch per row)
    Panels      panel surfaces with the openings cut out
    Openings    opening circles (null where a panel stays solid)
    Centres     panel centre points
    Distances   centre to attractor distance, metres
    Radii       radius actually used, mm (0 = solid panel)
    Boundary, PanelCount, Report

A radius too large for its panel is reduced to fit inside EdgeMargin. If even
RadiusMin does not fit, the panel stays solid. The Report counts both cases.
"""
import math

import Rhino
import Rhino.Geometry as rg
import Grasshopper

TOLERANCE = 1e-6                     # metres
MIN_SIZE = 0.001                     # smallest panel size, metres
MAX_PANELS = 5000                    # trimming thousands of holes is slow
RADIUS_LIMITS = (50.0, 500.0)        # mm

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


def layout(width, height, panel_width, panel_height, width_func, height_func):
    """Return rows of (x0, x1, z0, z1) panel cells, in metres."""
    values = {"Width": width, "Height": height,
              "PanelWidth": panel_width, "PanelHeight": panel_height}
    for name, value in values.items():
        if value is None or value <= TOLERANCE:
            raise ValueError("{} must be a number greater than zero.".format(name))

    width_at = make_function(width_func, "W", "WidthFunc")
    height_at = make_function(height_func, "H", "HeightFunc")
    base = {"W": panel_width, "H": panel_height}

    rows, total = [], 0
    row_spans = divide(height, lambda i, z: height_at(i=i, v=z / height, **base))
    for i, (z0, z1) in enumerate(row_spans):
        columns = divide(width, lambda j, x: width_at(
            i=i, j=j, u=x / width, v=z0 / height, **base))
        total += len(columns)
        if total > MAX_PANELS:
            raise ValueError("More than {} panels. Increase the sizes."
                             .format(MAX_PANELS))
        rows.append([(x0, x1, z0, z1) for x0, x1 in columns])
    return rows


def opening_radii(rows, attractor, r_min, r_max, margin, invert):
    """Return (distances, radii, reduced, solid). Lengths in metres."""
    distances = [[attractor.DistanceTo(rg.Point3d((x0 + x1) / 2, 0, (z0 + z1) / 2))
                  for x0, x1, z0, z1 in row] for row in rows]
    flat = [d for row in distances for d in row]
    near, far = min(flat), max(flat)

    radii, reduced, solid = [], 0, 0
    for row, row_distances in zip(rows, distances):
        row_radii = []
        for (x0, x1, z0, z1), distance in zip(row, row_distances):
            t = (distance - near) / (far - near) if far - near > TOLERANCE else 0.0
            if invert:
                t = 1.0 - t
            radius = r_min + (r_max - r_min) * t
            fit = min(x1 - x0, z1 - z0) / 2 - margin
            if fit < r_min - TOLERANCE:
                radius = 0.0
                solid += 1
            elif radius > fit + TOLERANCE:
                radius = fit
                reduced += 1
            row_radii.append(radius)
        radii.append(row_radii)
    return distances, radii, reduced, solid


def build_panel(cell, radius):
    """Return (panel brep, opening curve or None, centre) in metres."""
    x0, x1, z0, z1 = cell
    plane = rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis)
    centre = rg.Point3d((x0 + x1) / 2, 0, (z0 + z1) / 2)
    surface = rg.PlaneSurface(plane, rg.Interval(x0, x1), rg.Interval(z0, z1))
    if radius <= 0:
        return surface.ToBrep(), None, centre

    outline = rg.Rectangle3d(
        plane, rg.Interval(x0, x1), rg.Interval(z0, z1)).ToNurbsCurve()
    circle = rg.Circle(
        rg.Plane(centre, rg.Vector3d.XAxis, rg.Vector3d.ZAxis), radius
    ).ToNurbsCurve()
    breps = rg.Brep.CreatePlanarBreps([outline, circle], TOLERANCE)
    if not breps or len(breps) != 1:
        raise ValueError("Could not cut the opening at {}".format(centre))
    return breps[0], circle, centre


# --- Component ---------------------------------------------------------------
# Rhino 8.1: with MarshalGuids on (the default), lists of geometry leave the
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

if Attractor is None:
    raise ValueError("Connect a point to Attractor.")
low, high = RADIUS_LIMITS
if RadiusMin is None or RadiusMax is None or not low <= RadiusMin <= RadiusMax <= high:
    raise ValueError("Need {:.0f} <= RadiusMin <= RadiusMax <= {:.0f} mm."
                     .format(low, high))
margin_mm = 0.0 if EdgeMargin is None else EdgeMargin
if margin_mm < 1:
    raise ValueError("EdgeMargin must be at least 1 mm.")

doc_units = Rhino.RhinoDoc.ActiveDoc.ModelUnitSystem
to_model = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc_units)
scale = rg.Transform.Scale(rg.Point3d.Origin, to_model)
attractor_m = rg.Point3d(Attractor.X / to_model, Attractor.Y / to_model,
                         Attractor.Z / to_model)

cells = layout(Width, Height, PanelWidth, PanelHeight, WidthFunc, HeightFunc)
distances, radii, reduced, solid = opening_radii(
    cells, attractor_m, RadiusMin / 1000, RadiusMax / 1000,
    margin_mm / 1000, bool(Invert))

Panels = Grasshopper.DataTree[rg.Brep]()
Openings = Grasshopper.DataTree[rg.Curve]()
Centres = Grasshopper.DataTree[rg.Point3d]()
Distances = Grasshopper.DataTree[float]()
Radii = Grasshopper.DataTree[float]()

for i, row in enumerate(cells):
    path = Grasshopper.Kernel.Data.GH_Path(i)
    for cell, distance, radius in zip(row, distances[i], radii[i]):
        brep, circle, centre = build_panel(cell, radius)
        brep.Transform(scale)
        if circle is not None:
            circle.Transform(scale)
        centre.Transform(scale)
        Panels.Add(brep, path)
        Openings.Add(circle, path)
        Centres.Add(centre, path)
        Distances.Add(distance, path)
        Radii.Add(radius * 1000, path)

Boundary = rg.Rectangle3d(
    rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis),
    rg.Interval(0, Width * to_model),
    rg.Interval(0, Height * to_model)).ToNurbsCurve()
PanelCount = sum(len(row) for row in cells)

used = [r * 1000 for row in radii for r in row if r > 0]
Report = "\n".join([
    "{} panels, {} openings (document units: {})".format(
        PanelCount, len(used), doc_units),
    "Radius {:.0f} to {:.0f} mm".format(min(used), max(used))
    if used else "No openings",
    "{} reduced to fit their panel".format(reduced),
    "{} left solid (too small for RadiusMin)".format(solid)])
