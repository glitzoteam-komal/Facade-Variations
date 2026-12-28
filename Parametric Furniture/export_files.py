#! python3
"""Write the .3dm model and the DXF cut file for one set of slider values.

Run in Rhino 8 (ScriptEditor, Python 3). It does not change the open document.
Edit VALUES to export a different version of the bench.
"""
import os

import Rhino
import Rhino.Geometry as rg
import System

VALUES = dict(SeatWidth=550, PlanterDia=700, BackHeight=750,
              Length=3200, SlatThk=18, Gap=18)

LAYERS = (("Slats", (196, 145, 92)), ("Liner", (235, 225, 205)),
          ("Leg", (240, 240, 240)), ("Grass", (90, 140, 60)), ("Trunk", (110, 75, 50)),
          ("CutSheets", (40, 40, 40)))


def load_bench(folder):
    namespace = {"__name__": "bench"}
    with open(os.path.join(folder, "parametric_bench.py"), encoding="utf-8") as f:
        exec(compile(f.read(), "parametric_bench.py", "exec"), namespace)
    return namespace


def write_3dm(path, result):
    model = Rhino.FileIO.File3dm()
    model.Settings.ModelUnitSystem = Rhino.UnitSystem.Millimeters
    model.Settings.ModelAbsoluteTolerance = 0.01
    for name, rgb in LAYERS:
        layer = Rhino.DocObjects.Layer()
        layer.Name = name
        layer.Color = System.Drawing.Color.FromArgb(*rgb)
        model.AllLayers.Add(layer)
    for index, (name, _) in enumerate(LAYERS):
        items = result[name]
        if not isinstance(items, list):
            items = [items]
        for number, item in enumerate(items, 1):
            attributes = Rhino.DocObjects.ObjectAttributes()
            attributes.LayerIndex = index
            attributes.Name = "{} {:03d}".format(name, number)
            if isinstance(item, rg.Brep):
                model.Objects.AddBrep(item, attributes)
            else:
                model.Objects.AddCurve(item, attributes)
    if not model.Write(path, 8):
        raise IOError("Could not write " + path)


def write_dxf(path, bench, result):
    """Plain R12 DXF in millimetres: layers SHEET, CUT and LABEL."""
    lines = []

    def add(*pairs):
        for code, value in zip(pairs[::2], pairs[1::2]):
            lines.append(str(code))
            lines.append("{:.3f}".format(value) if isinstance(value, float) else str(value))

    def polyline(layer, points):
        add(0, "POLYLINE", 8, layer, 66, 1, 70, 1)
        for x, y in points:
            add(0, "VERTEX", 8, layer, 10, float(x), 20, float(y))
        add(0, "SEQEND", 8, layer)

    width, height = bench["SHEET"]
    add(0, "SECTION", 2, "ENTITIES")
    for k in range(result["sheets"]):
        ox, oy = bench["sheet_origin"](k)
        polyline("SHEET", [(ox, oy), (ox + width, oy),
                           (ox + width, oy + height), (ox, oy + height)])
    for number, k, points in result["parts"]:
        ox, oy = bench["sheet_origin"](k)
        placed = [(ox + x, oy + y) for x, y in points]
        polyline("CUT", placed)
        # Label just inside the outline, next to its longest edge.
        a, b = max(zip(placed, placed[1:] + placed[:1]),
                   key=lambda e: (e[1][0] - e[0][0]) ** 2 + (e[1][1] - e[0][1]) ** 2)
        length = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        side = 1 if signed_area(placed) > 0 else -1
        x = (a[0] + b[0]) / 2 - side * (b[1] - a[1]) / length * 20
        y = (a[1] + b[1]) / 2 + side * (b[0] - a[0]) / length * 20
        add(0, "TEXT", 8, "LABEL", 10, x, 20, y, 40, 20.0, 1, number,
            72, 1, 73, 2, 11, x, 21, y)
    add(0, "ENDSEC", 0, "EOF")
    with open(path, "w", encoding="ascii", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")


def signed_area(points):
    return sum(a[0] * b[1] - b[0] * a[1]
               for a, b in zip(points, points[1:] + points[:1])) / 2


def export(folder, values=VALUES):
    bench = load_bench(folder)
    result = bench["build"](**values)
    write_3dm(os.path.join(folder, "parametric_bench.3dm"), result)
    write_dxf(os.path.join(folder, "parametric_bench_cut.dxf"), bench, result)
    return result


if __name__ == "__main__":
    print(export(os.path.dirname(os.path.abspath(__file__)))["Report"])
