#! python3
"""Solar responsive tower - Rhino 8 Grasshopper, Script component.

Four perforated facades. The more direct sun a face receives, the smaller its
openings. Each face has one opening size. North is Rhino's +Y axis.

Inputs  (Item Access)
    Side, Height    plan side and tower height, metres
    RadiusMin       opening radius of the most exposed face, metres
    RadiusMax       opening radius of an unexposed face, metres
    Spacing         distance between neighbouring hole centres, metres
    Frame           solid border on each face, metres
    Depth           wall thickness, metres
    Latitude        degrees, positive north
    Month           0 = whole year, 1-12 = the 21st of that month
    ManualSun       False: calculated sun path. True: use SunPoint
    SunPoint        point in Rhino; its direction from the tower is the sun

Outputs
    Facade          four walls, one branch each: South, East, North, West
    Exposure        per face. Calculated: kWh/m2 per day of clear sky direct
                    sun. Manual: cosine of the sun's angle to the face, 0 to 1
    Radii           opening radius per face, metres
    SunPath         sun paths for 21 June, March and December (guide curves)
    Report          summary
"""
import math

import Rhino
import Rhino.Geometry as rg
import Grasshopper

FACES = ("South", "East", "North", "West")
NORMALS = ((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0))
GAP = 0.1            # smallest solid strip between two openings, metres
STEP = 0.25          # time step through the day, hours
TOL = 1e-6


def day_of_year(month):
    return (31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365)[month - 1] - (
        31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month - 1] + 21


def sun_vector(latitude, day, hour):
    """Unit vector towards the sun (x east, y north, z up), solar time."""
    dec = math.radians(23.45) * math.sin(2 * math.pi * (284 + day) / 365)
    lat = math.radians(latitude)
    angle = math.radians(15 * (hour - 12))
    return (-math.cos(dec) * math.sin(angle),
            math.cos(lat) * math.sin(dec) - math.sin(lat) * math.cos(dec) * math.cos(angle),
            math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(angle))


def intensity(up):
    """Clear sky direct irradiance, kW/m2, for a sun with vertical part `up`."""
    altitude = math.degrees(math.asin(min(1.0, up)))
    air_mass = 1 / (up + 0.50572 * (altitude + 6.07995) ** -1.6364)
    return 1.353 * 0.7 ** (air_mass ** 0.678)


def daily_exposure(latitude, month):
    """kWh/m2 per day on each face. month 0 averages all twelve months."""
    months = range(1, 13) if month == 0 else [month]
    totals = [0.0] * 4
    for m in months:
        for k in range(int(24 / STEP)):
            s = sun_vector(latitude, day_of_year(m), (k + 0.5) * STEP)
            if s[2] <= 0:                      # below the horizon
                continue
            energy = intensity(s[2]) * STEP
            for f, n in enumerate(NORMALS):
                cos_angle = s[0] * n[0] + s[1] * n[1]
                totals[f] += energy * max(0.0, cos_angle)
    return [t / len(months) for t in totals]


def manual_exposure(direction):
    """Cosine of incidence per face for one sun direction."""
    length = math.sqrt(sum(c * c for c in direction))
    if length < TOL or direction[2] <= 0:
        return [0.0] * 4
    s = [c / length for c in direction]
    return [max(0.0, s[0] * n[0] + s[1] * n[1]) for n in NORMALS]


def radii_from(exposure, r_min, r_max, manual):
    """More sun gives a smaller radius."""
    if manual:
        factors = exposure                     # already 0 to 1
    else:
        low, high = min(exposure), max(exposure)
        factors = [(e - low) / (high - low) if high - low > TOL else 0.0
                   for e in exposure]
    return [r_max - (r_max - r_min) * t for t in factors]


def hole_centres(width, height, spacing, inset):
    """Diagonal (45 degree) grid of (x, z) inside the inset border."""
    step = spacing / 2 ** 0.5
    spans = (width - 2 * inset, height - 2 * inset)
    if min(spans) < 0:
        raise ValueError("The face is too small for these openings.")
    nx, nz = (int(s / step + TOL) for s in spans)
    dx = spans[0] / nx if nx else 0
    dz = spans[1] / nz if nz else 0
    return [(inset + i * dx, inset + k * dz)
            for k in range(nz + 1) for i in range(nx + 1) if (i + k) % 2 == 0]


def south_wall(side, height, depth, centres, radius):
    """Wall on the south side. It stops `depth` short of the far corner, where
    the next wall (rotated 90 degrees) fills the gap without overlapping."""
    y = -side / 2
    plane = rg.Plane(rg.Point3d(-side / 2, y, 0),
                     rg.Vector3d.XAxis, rg.Vector3d.ZAxis)
    curves = [rg.Rectangle3d(plane, rg.Interval(0, side - depth),
                             rg.Interval(0, height)).ToNurbsCurve()]
    for x, z in centres:
        centre = rg.Point3d(x - side / 2, y, z)
        curves.append(rg.Circle(rg.Plane(centre, rg.Vector3d.XAxis,
                                         rg.Vector3d.ZAxis), radius).ToNurbsCurve())
    breps = rg.Brep.CreatePlanarBreps(curves, TOL)
    if not breps or len(breps) != 1:
        raise ValueError("Could not cut the openings.")
    path = rg.LineCurve(rg.Point3d.Origin, rg.Point3d(0, depth, 0))
    solid = breps[0].Faces[0].CreateExtrusion(path, True)
    if solid is None:
        raise ValueError("Could not give the wall a thickness.")
    return solid


def sun_path(latitude, day, distance):
    points = []
    for k in range(97):
        s = sun_vector(latitude, day, k * 0.25)
        if s[2] >= 0:
            points.append(rg.Point3d(s[0] * distance, s[1] * distance, s[2] * distance))
    return rg.Polyline(points).ToNurbsCurve() if len(points) > 1 else None


# --- Component ---------------------------------------------------------------
# Rhino 8.1: with MarshalGuids on, lists of geometry do not preview.
try:
    component = getattr(ghenv.Component, "__implementation__", ghenv.Component)
except (NameError, AttributeError):
    component = None
if component is not None and component.MarshalGuids:
    component.MarshalGuids = False
    component.OnPingDocument().ScheduleSolution(
        5, lambda doc: component.ExpireSolution(False))

if not 0 < RadiusMin <= RadiusMax:
    raise ValueError("Need 0 < RadiusMin <= RadiusMax.")
if Spacing < 2 * RadiusMax + GAP - TOL:
    raise ValueError("Openings would touch. Spacing must be at least {:.2f} m."
                     .format(2 * RadiusMax + GAP))
if not 0 < Depth <= Frame:
    raise ValueError("Depth must be above 0 and no larger than Frame.")
if not -66 <= Latitude <= 66:
    raise ValueError("Latitude must be between -66 and 66.")
month = int(round(Month))
if not 0 <= month <= 12:
    raise ValueError("Month must be 0 to 12.")

to_model = Rhino.RhinoMath.UnitScale(
    Rhino.UnitSystem.Meters, Rhino.RhinoDoc.ActiveDoc.ModelUnitSystem)
scale = rg.Transform.Scale(rg.Point3d.Origin, to_model)

manual = bool(ManualSun)
if manual:
    if SunPoint is None:
        raise ValueError("Connect a point to SunPoint.")
    direction = (SunPoint.X / to_model, SunPoint.Y / to_model,
                 SunPoint.Z / to_model - Height / 2)
    Exposure = manual_exposure(direction)
else:
    Exposure = daily_exposure(Latitude, month)
Radii = radii_from(Exposure, RadiusMin, RadiusMax, manual)

centres = hole_centres(Side, Height, Spacing, Frame + RadiusMax)
Facade = Grasshopper.DataTree[rg.Brep]()
for f, radius in enumerate(Radii):
    wall = south_wall(Side, Height, Depth, centres, radius)
    wall.Transform(rg.Transform.Rotation(
        f * math.pi / 2, rg.Vector3d.ZAxis, rg.Point3d.Origin))
    wall.Transform(scale)
    Facade.Add(wall, Grasshopper.Kernel.Data.GH_Path(f))

SunPath = []
for m in (6, 3, 12):
    curve = sun_path(Latitude, day_of_year(m), max(Side * 2, Height * 1.1))
    if curve is not None:
        curve.Transform(scale)
        SunPath.append(curve)

if manual:
    title, unit = "Manual sun (one direction)", "cos"
else:
    title = "Whole year" if month == 0 else "21st of month {}".format(month)
    title += ", latitude {:.1f}".format(Latitude)
    unit = "kWh/m2/day"
Report = "\n".join([title] + [
    "{:5s}  {:.2f} {}  radius {:.2f} m".format(name, e, unit, r)
    for name, e, r in zip(FACES, Exposure, Radii)]
    + ["{} openings per face".format(len(centres))])
