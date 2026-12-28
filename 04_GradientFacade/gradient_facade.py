#! python3
"""Perforated gradient facade - Rhino 8 Grasshopper, Script component.

One flat facade with a diagonal grid of circular openings. The radius of each
opening depends on its distance to one attractor point.

Inputs  (Item Access)
    Width, Height   facade size in METRES
    Attractor       point, in Rhino model units
    RadiusMin       smallest opening radius, mm (50 to 500)
    RadiusMax       largest opening radius, mm (50 to 500)
    Spacing         distance between neighbouring hole centres, METRES
    Frame           solid border around the pattern, METRES
    Depth           wall thickness, mm (0 = surface only)
    Invert          False: large openings near the attractor
                    True:  small openings near the attractor

Outputs
    Facade          the perforated facade
    Radii           radius of every opening, mm
    Report          summary

Openings never touch: if RadiusMax does not fit the Spacing, the whole radius
range is limited to what fits, and the Report says so.
"""
import Rhino
import Rhino.Geometry as rg

GAP = 0.04                  # smallest solid strip between two openings, metres
MAX_HOLES = 3000
RADIUS_LIMITS = (50.0, 500.0)
TOL = 1e-6


def hole_centres(width, height, spacing, inset):
    """Diagonal (45 degree) grid of (x, z), centred inside the inset border."""
    step = spacing / 2 ** 0.5
    spans = (width - 2 * inset, height - 2 * inset)
    if min(spans) < 0:
        raise ValueError("Frame leaves no room for openings.")
    nx, nz = (int(s / step + TOL) for s in spans)
    if (nx + 1) * (nz + 1) / 2 > MAX_HOLES:
        raise ValueError("Too many openings. Increase Spacing.")
    # stretch the step slightly so the pattern reaches the border on all sides
    dx = spans[0] / nx if nx else 0
    dz = spans[1] / nz if nz else 0
    return [(inset + i * dx, inset + k * dz)
            for k in range(nz + 1) for i in range(nx + 1) if (i + k) % 2 == 0]


def radius_list(centres, attractor, r_min, r_max, invert):
    distances = [attractor.DistanceTo(rg.Point3d(x, 0, z)) for x, z in centres]
    near, far = min(distances), max(distances)
    radii = []
    for distance in distances:
        t = (distance - near) / (far - near) if far - near > TOL else 0.0
        if not invert:
            t = 1.0 - t
        radii.append(r_min + (r_max - r_min) * t)
    return radii


def build(width, height, centres, radii, depth):
    """Perforated wall in metres: front face at y = 0, thickness towards +Y."""
    plane = rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis)
    curves = [rg.Rectangle3d(plane, rg.Interval(0, width),
                             rg.Interval(0, height)).ToNurbsCurve()]
    for (x, z), r in zip(centres, radii):
        circle_plane = rg.Plane(rg.Point3d(x, 0, z),
                                rg.Vector3d.XAxis, rg.Vector3d.ZAxis)
        curves.append(rg.Circle(circle_plane, r).ToNurbsCurve())
    breps = rg.Brep.CreatePlanarBreps(curves, TOL)
    if not breps or len(breps) != 1:
        raise ValueError("Could not cut the openings.")
    if depth <= 0:
        return breps[0]
    path = rg.LineCurve(rg.Point3d.Origin, rg.Point3d(0, depth, 0))
    solid = breps[0].Faces[0].CreateExtrusion(path, True)
    if solid is None:
        raise ValueError("Could not give the facade a thickness.")
    return solid


# --- Component ---------------------------------------------------------------
if Attractor is None:
    raise ValueError("Connect a point to Attractor.")
low, high = RADIUS_LIMITS
if not low <= RadiusMin <= RadiusMax <= high:
    raise ValueError("Need {:.0f} <= RadiusMin <= RadiusMax <= {:.0f} mm."
                     .format(low, high))
if min(Width, Height, Spacing) <= 0 or Frame < 0 or Depth < 0:
    raise ValueError("Sizes must be positive.")

to_model = Rhino.RhinoMath.UnitScale(
    Rhino.UnitSystem.Meters, Rhino.RhinoDoc.ActiveDoc.ModelUnitSystem)
attractor_m = rg.Point3d(Attractor.X / to_model, Attractor.Y / to_model,
                         Attractor.Z / to_model)

fit = (Spacing - GAP) / 2
r_max = min(RadiusMax / 1000, fit)
r_min = min(RadiusMin / 1000, r_max)
if r_max <= 0:
    raise ValueError("Spacing is too small for any opening.")

centres = hole_centres(Width, Height, Spacing, Frame + r_max)
radii = radius_list(centres, attractor_m, r_min, r_max, bool(Invert))
Facade = build(Width, Height, centres, radii, Depth / 1000)
Facade.Transform(rg.Transform.Scale(rg.Point3d.Origin, to_model))
Radii = [r * 1000 for r in radii]

Report = "{} openings, radius {:.0f} to {:.0f} mm".format(
    len(radii), min(Radii), max(Radii))
if RadiusMax / 1000 > fit + TOL:
    Report += "\nLimited to {:.0f} mm by Spacing".format(fit * 1000)
