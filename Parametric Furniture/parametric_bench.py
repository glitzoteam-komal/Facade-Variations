#! python3
"""Parametric slatted planter bench - Rhino 8 Grasshopper, Script component.

A floating seat with a wave-shaped backrest runs into a round planter pod.
The form is cut into parallel flat slats, ready for sheet material.

X runs along the bench from the seat tip (0) to the far side of the pod.
-Y is the front, +Y the back, Z is up. All inputs are millimetres.

Inputs  (Item Access)
    SeatWidth     seat depth in front of the backrest, 450 to 700
    PlanterDia    clear diameter of the tree opening, 500 to 1200
    BackHeight    backrest peak above the seat, 0 to 1200
    Length        overall length, 2500 to 4500
    SlatThk       slat thickness, 12 to 25
    Gap           clear space between slats, 5 to 40

Outputs
    Slats         one closed solid per slat, tip to pod
    Liner         planter liner and raised rim
    Leg           angled support leg and spine beam
    Grass, Trunk  planting, for context only
    CutSheets     slat outlines laid flat on 2440 x 1220 sheets
    Report        summary
"""
import math

import Rhino
import Rhino.Geometry as rg

# --- Fixed design values, millimetres ----------------------------------------
SEAT_H = 450.0          # floor to seat surface
ARM_T = 120.0           # thickness of the floating seat
RIM = 300.0             # seating ring around the liner
LINER_T = 20.0          # liner wall
LINER_LIP = 30.0        # liner stands this far above the seat
PLANTER_DEPTH = 300.0   # planter floor below the seat surface
BASE_RATIO = 0.60       # pod base radius / pod radius
BOWL_RATIO = 0.68       # pod underside height at the rim / seat height
TIP_LEN = 180.0         # length of the rounded seat tip
BLEND = 200.0           # plan fillet between seat and pod
EDGE_R = 45.0           # rounding of the slat edges
RECLINE = 15.0          # backrest lean from vertical, degrees
ROOT_R = 150.0          # seat to backrest curve
CREST_T = 70.0          # backrest thickness at the crest
SHEET = (2440.0, 1220.0)
MARGIN = 10.0           # spacing between parts on a sheet

LIMITS = {
    "SeatWidth": (450, 700), "PlanterDia": (500, 1200), "BackHeight": (0, 1200),
    "Length": (2500, 4500), "SlatThk": (12, 25), "Gap": (5, 40),
}


# --- Form ---------------------------------------------------------------------
def smooth_max(a, b, k):
    return max(a, b) + max(k - abs(a - b), 0.0) ** 2 / (4 * k)


def smooth_min(a, b, k):
    return -smooth_max(-a, -b, k)


def layout(seat_width, planter_dia, back_height, length):
    """Positions that follow from the slider values."""
    notch = planter_dia / 2 + LINER_T           # hole cut in the slats
    pod = notch + RIM                           # pod radius
    cx = length - pod                           # pod centre
    back_end = cx - notch                       # backrest dies at the planter
    back_start = 0.08 * back_end
    return dict(W=seat_width, D=planter_dia, H=back_height, L=length,
                notch=notch, R=pod, cx=cx, x0=back_start,
                xp=(back_start + back_end) / 2, x1=back_end)


def half_width(p, x):
    """Plan outline: half the seat width, merged into the pod circle."""
    seat = 0.0
    if x <= p["cx"]:
        u = min(max(x / TIP_LEN, 0.0), 1.0)
        seat = p["W"] / 2 * math.sqrt(1 - (1 - u) ** 2)
    circle = math.sqrt(max(p["R"] ** 2 - (x - p["cx"]) ** 2, 0.0))
    if circle == 0:
        return seat
    return smooth_max(seat, circle, BLEND)


def back_rise(p, x):
    """Backrest height above the seat at station x (raised cosine wave)."""
    if not p["x0"] < x < p["x1"]:
        return 0.0
    if x <= p["xp"]:
        u = (x - p["x0"]) / (p["xp"] - p["x0"])
    else:
        u = (p["x1"] - x) / (p["x1"] - p["xp"])
    return p["H"] * (0.5 - 0.5 * math.cos(math.pi * u))


def underside(p, x, y):
    """Bottom surface: flat under the seat, a cone under the pod."""
    rho = math.hypot(x - p["cx"], y)
    base = BASE_RATIO * p["R"]
    bowl = BOWL_RATIO * SEAT_H * (rho - base) / (p["R"] - base)
    return smooth_min(SEAT_H - ARM_T, max(bowl, 0.0), 40.0)


def bezier(points, n=18):
    """Points along a Bezier curve with the given control points (De Casteljau)."""
    out = []
    for i in range(n + 1):
        t = i / n
        q = list(points)
        while len(q) > 1:
            q = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1])
                 for a, b in zip(q, q[1:])]
        out.append(q[0])
    return out


def spine(p):
    """Support beam: start, end and width. It runs 60 mm into the pod."""
    start = 0.14 * p["cx"] + 180
    end = max(p["cx"] - p["R"] + 60, start + 200)
    return start, end, 0.4 * p["W"]


def simplify(points, tolerance=0.25):
    """Drop points that lie within `tolerance` of the outline without them."""
    if len(points) < 3:
        return points
    (ax, ay), (bx, by) = points[0], points[-1]
    length = math.hypot(bx - ax, by - ay) or 1.0
    far, index = max((abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / length, i)
                     for i, (x, y) in enumerate(points[1:-1], 1))
    if far <= tolerance:
        return [points[0], points[-1]]
    return (simplify(points[:index + 1], tolerance)[:-1]
            + simplify(points[index:], tolerance))


def section(p, x, thickness):
    """Closed (y, z) outline of the slat at station x, or None if too small."""
    h = half_width(p, x)
    if h < 40:
        return None
    rise = back_rise(p, x)
    blend = min(rise / 200.0, 1.0)          # 0 = plain edge, 1 = full backrest
    edge = min(EDGE_R, 0.45 * h)
    root = min(ROOT_R, 0.4 * rise)
    lean = rise * math.tan(math.radians(RECLINE))
    crest = CREST_T * blend

    y_seat = h - (1 - blend) * edge         # where the seat meets the backrest
    z_top = SEAT_H + rise - crest / 2
    y_front = y_seat + root + lean          # front of the crest
    y_rear = y_front + crest

    front_low = underside(p, x, -h + edge)
    rear_low = underside(p, x, h - edge)

    # 1. underside, front to back
    n = 48
    ys = [-h + edge + (2 * h - 2 * edge) * i / n for i in range(n + 1)]
    # Where the slat sits on the support beam, notch it so the two do not clash.
    start, end, width = spine(p)
    top = SEAT_H - ARM_T
    half = width / 2
    seated = x + thickness / 2 > start and x - thickness / 2 < end and half < h - edge
    if seated:
        ys = sorted(ys + [-half - 0.6, -half, half, half + 0.6])
    pts = [(y, max(underside(p, x, y), top) if seated and abs(y) <= half
            else underside(p, x, y)) for y in ys]
    # 2. back face, bottom to crest
    back = bezier([(y_rear, z_top),
                   (y_rear + (1 - blend) * edge,
                    z_top - blend * 0.45 * (z_top - rear_low)),
                   (h + blend * (root + 60), rear_low),
                   (h - edge, rear_low)], 28)
    pts += back[::-1]
    # 3. rounded crest
    mid = (y_front + y_rear) / 2
    pts += [(mid + crest / 2 * math.cos(a), z_top + crest / 2 * math.sin(a))
            for a in [math.pi * i / 8 for i in range(9)]]
    # 4. backrest front face, crest down to the seat
    pts += bezier([(y_front, z_top), (y_seat + root, SEAT_H), (y_seat, SEAT_H)], 28)
    # 5. planter opening
    dx = x - p["cx"]
    nearest = max(abs(dx) - thickness / 2, 0.0)     # widest chord in the plate
    if nearest < p["notch"]:
        c = math.sqrt(p["notch"] ** 2 - nearest ** 2)
        if c > 10:
            floor = SEAT_H - PLANTER_DEPTH
            pts += [(c, SEAT_H), (c, floor), (-c, floor), (-c, SEAT_H)]
    # 6. rounded front edge
    pts += bezier([(-h + edge, SEAT_H), (-h, SEAT_H),
                   (-h, front_low), (-h + edge, front_low)])

    clean = [pts[0]]
    for q in pts[1:]:
        if math.dist(q, clean[-1]) > 0.5:
            clean.append(q)
    if math.dist(clean[0], clean[-1]) <= 0.5:
        clean.pop()
    # A closed loop is simplified as two open halves, split at the farthest point.
    far = max(range(len(clean)), key=lambda i: math.dist(clean[i], clean[0]))
    return (simplify(clean[:far + 1])[:-1]
            + simplify(clean[far:] + [clean[0]])[:-1])


def stations(length, thickness, gap):
    """Centre of every slat, the set being centred on the length."""
    pitch = thickness + gap
    count = int((length + gap) // pitch)
    start = (length - (count * pitch - gap)) / 2 + thickness / 2
    return [start + i * pitch for i in range(count)]


# --- Solids -------------------------------------------------------------------
def closed_polyline(points):
    return rg.Polyline(list(points) + [points[0]]).ToNurbsCurve()


def extrude(curve, vector):
    surface = rg.Surface.CreateExtrusion(curve, vector)
    solid = surface.ToBrep().CapPlanarHoles(0.01)
    if solid is None or not solid.IsSolid:
        raise ValueError("Could not close a solid.")
    if solid.SolidOrientation == rg.BrepSolidOrientation.Inward:
        solid.Flip()
    return solid


def slat_solid(outline, x, thickness):
    x0 = x - thickness / 2
    curve = closed_polyline([rg.Point3d(x0, y, z) for y, z in outline])
    return extrude(curve, rg.Vector3d(thickness, 0, 0))


def liner_solid(p):
    z0, z1 = SEAT_H - PLANTER_DEPTH, SEAT_H + LINER_LIP
    r0, r1 = p["D"] / 2, p["notch"]
    cx = p["cx"]
    profile = closed_polyline([rg.Point3d(cx + r, 0, z) for r, z in
                               ((r0, z0), (r1, z0), (r1, z1), (r0, z1))])
    axis = rg.Line(rg.Point3d(cx, 0, 0), rg.Point3d(cx, 0, 1))
    return rg.RevSurface.Create(profile, axis).ToBrep()


def leg_solid(p):
    """Spine beam under the seat with a strut kicked out towards the tip."""
    top = SEAT_H - ARM_T
    xa, xb, width = spine(p)
    outline = [(xa, top), (xb, top), (xb, top - 50), (xa + 140, top - 50),
               (xa - 130, 0), (xa - 270, 0)]
    curve = closed_polyline([rg.Point3d(x, -width / 2, z) for x, z in outline])
    return extrude(curve, rg.Vector3d(0, width, 0))


def planting_solids(p):
    centre = rg.Point3d(p["cx"], 0, SEAT_H - PLANTER_DEPTH)
    grass = rg.Cylinder(rg.Circle(rg.Plane(centre, rg.Vector3d.ZAxis), p["D"] / 2),
                        PLANTER_DEPTH - 10).ToBrep(True, True)
    top = rg.Point3d(p["cx"], 0, SEAT_H - 10)
    trunk = rg.Cylinder(rg.Circle(rg.Plane(top, rg.Vector3d.ZAxis), 35),
                        1900).ToBrep(True, True)
    return grass, trunk


# --- Flat cut layout ----------------------------------------------------------
def rotate(points, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    out = [(x * c - y * s, x * s + y * c) for x, y in points]
    mx, my = min(q[0] for q in out), min(q[1] for q in out)
    return [(x - mx, y - my) for x, y in out]


def best_turn(points):
    """Rotation that fits the sheet with the smallest bounding box."""
    best = None
    for angle in range(0, 180, 5):
        turned = rotate(points, angle)
        w = max(q[0] for q in turned)
        h = max(q[1] for q in turned)
        fits = w <= SHEET[0] - 2 * MARGIN and h <= SHEET[1] - 2 * MARGIN
        score = (not fits, w * h)
        if best is None or score < best[0]:
            best = (score, turned, w, h)
    return best[1], best[2], best[3], not best[0][0]


def nest(outlines):
    """Shelf packing by bounding box. Returns parts, sheet count, oversize ids.

    Each part is (slat number, sheet index, points in sheet coordinates).
    """
    turned = [(i,) + best_turn(o) for i, o in enumerate(outlines, 1)]
    turned.sort(key=lambda t: -t[3])                  # tallest first
    shelves, parts, oversize, sheet_heights = [], [], [], []
    for number, pts, w, h, fits in turned:
        if not fits:
            oversize.append(number)
            continue
        shelf = next((s for s in shelves
                      if s["x"] + w + MARGIN <= SHEET[0] and h <= s["h"]), None)
        if shelf is None:
            index = next((k for k, used in enumerate(sheet_heights)
                          if used + h + MARGIN <= SHEET[1]), None)
            if index is None:
                sheet_heights.append(MARGIN)
                index = len(sheet_heights) - 1
            shelf = dict(sheet=index, x=MARGIN, y=sheet_heights[index], h=h)
            sheet_heights[index] += h + MARGIN
            shelves.append(shelf)
        parts.append((number, shelf["sheet"],
                      [(x + shelf["x"], y + shelf["y"]) for x, y in pts]))
        shelf["x"] += w + MARGIN
    return parts, len(sheet_heights), oversize


def sheet_origin(index):
    """Sheets are stacked in the plan, well in front of the bench."""
    return (0.0, -3000.0 - index * (SHEET[1] + 200))


# --- Build --------------------------------------------------------------------
def build(SeatWidth, PlanterDia, BackHeight, Length, SlatThk, Gap):
    """All geometry in millimetres for one set of slider values."""
    values = dict(SeatWidth=SeatWidth, PlanterDia=PlanterDia,
                  BackHeight=BackHeight, Length=Length, SlatThk=SlatThk, Gap=Gap)
    for name, value in values.items():
        low, high = LIMITS[name]
        if value is None or not low <= value <= high:
            raise ValueError("{} must be {} to {} mm.".format(name, low, high))

    p = layout(SeatWidth, PlanterDia, BackHeight, Length)
    outlines, slats = [], []
    for x in stations(Length, SlatThk, Gap):
        outline = section(p, x, SlatThk)
        if outline is None:
            continue
        outlines.append(outline)
        slats.append(slat_solid(outline, x, SlatThk))

    parts, sheets, oversize = nest(outlines)
    cut = []
    for k in range(sheets):
        ox, oy = sheet_origin(k)
        cut.append(closed_polyline([rg.Point3d(ox + x, oy + y, 0) for x, y in
                                    ((0, 0), (SHEET[0], 0), SHEET, (0, SHEET[1]))]))
    for _, k, pts in parts:
        ox, oy = sheet_origin(k)
        cut.append(closed_polyline([rg.Point3d(ox + x, oy + y, 0) for x, y in pts]))

    report = [
        "Slats: {} x {:.0f} mm, gap {:.0f} mm".format(len(slats), SlatThk, Gap),
        "Overall length {:.0f} mm, pod diameter {:.0f} mm".format(Length, 2 * p["R"]),
        "Seat height {:.0f} mm, seat width {:.0f} mm".format(SEAT_H, SeatWidth),
        "Backrest peak {:.0f} mm above seat ({:.0f} mm from floor)".format(
            BackHeight, SEAT_H + BackHeight),
        "Sheets 2440 x 1220: {} (bounding box packing)".format(sheets),
    ]
    if oversize:
        report.append("Too large for one sheet, split these slats: "
                      + ", ".join(str(n) for n in sorted(oversize)))

    grass, trunk = planting_solids(p)
    return dict(Slats=slats, Liner=liner_solid(p), Leg=leg_solid(p),
                Grass=grass, Trunk=trunk, CutSheets=cut,
                Report="\n".join(report), outlines=outlines, parts=parts,
                sheets=sheets, oversize=oversize, params=p)


# --- Component ----------------------------------------------------------------
if "SeatWidth" in globals():
    # Rhino 8.1: with MarshalGuids on, lists of geometry do not preview.
    try:
        component = getattr(ghenv.Component, "__implementation__", ghenv.Component)
    except (NameError, AttributeError):
        component = None
    if component is not None and component.MarshalGuids:
        component.MarshalGuids = False
        component.OnPingDocument().ScheduleSolution(
            5, lambda doc: component.ExpireSolution(False))

    result = build(SeatWidth, PlanterDia, BackHeight, Length, SlatThk, Gap)

    scale = rg.Transform.Scale(rg.Point3d.Origin, Rhino.RhinoMath.UnitScale(
        Rhino.UnitSystem.Millimeters, Rhino.RhinoDoc.ActiveDoc.ModelUnitSystem))
    for key in ("Slats", "CutSheets"):
        for item in result[key]:
            item.Transform(scale)
    for key in ("Liner", "Leg", "Grass", "Trunk"):
        result[key].Transform(scale)

    Slats = result["Slats"]
    Liner = result["Liner"]
    Leg = result["Leg"]
    Grass = result["Grass"]
    Trunk = result["Trunk"]
    CutSheets = result["CutSheets"]
    Report = result["Report"]
