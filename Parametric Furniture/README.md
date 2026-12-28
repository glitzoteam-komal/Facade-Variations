# Parametric planter bench

A slatted bench with a wave-shaped backrest that runs into a round tree planter. Built for **Rhino 8** and **Grasshopper** with one Python 3 Script component and no extra plug-ins.

![Default bench](previews/01_default.png)

## Files

| File | What it is |
|---|---|
| `parametric_bench.gh` | Grasshopper definition with the sliders |
| `parametric_bench.py` | Source of the script component |
| `parametric_bench.3dm` | The bench at default values, on layers, in millimetres |
| `parametric_bench_cut.dxf` | Slat outlines at default values on 2440 x 1220 sheets (layers `SHEET`, `CUT`, `LABEL`) |
| `export_files.py` | Rewrites the `.3dm` and `.dxf` for new values |
| `previews/` | Default, flat backrest, largest sizes, front view |

## How to use

1. Open `parametric_bench.gh` in Grasshopper (millimetre document recommended).
2. Move the sliders.
3. To export a new size, edit `VALUES` in `export_files.py` and run it in Rhino's ScriptEditor.

The `.gh` holds its own copy of the script. After editing `parametric_bench.py`, paste it into the component again.

## Sliders (mm)

| Slider | Range | Default | Meaning |
|---|---|---|---|
| `SeatWidth` | 450 to 700 | 550 | Seat depth in front of the backrest |
| `PlanterDia` | 500 to 1200 | 700 | Clear diameter of the tree opening |
| `BackHeight` | 0 to 1200 | 750 | Backrest peak above the seat |
| `Length` | 2500 to 4500 | 3200 | Tip to far side of the pod |
| `SlatThk` | 12 to 25 | 18 | Slat thickness |
| `Gap` | 5 to 40 | 18 | Space between slats |

Seat height is fixed at 450 mm. Other fixed values are at the top of the script.

## The maths

X runs along the bench, -Y is the front, Z is up. Every slat is the cross section of the form at one value of x.

**Positions**
- Hole radius in the slats: `rn = PlanterDia/2 + 20` (20 mm liner).
- Pod radius: `R = rn + 300` (300 mm seating ring).
- Pod centre: `cx = Length - R`.

**Slats**
- Pitch `p = t + g`, count `n = floor((L + g) / p)`.
- First centre `x0 = (L - (n p - g)) / 2 + t/2`, then `xi = x0 + i p`.

**Plan outline** (half width `h(x)`)
- Seat: `a = W/2 * sqrt(1 - (1 - u)^2)`, `u = min(x/180, 1)`. This rounds the tip.
- Pod circle: `c = sqrt(R^2 - (x - cx)^2)`.
- They are joined with a smooth maximum, `max(a,c) + max(k - |a-c|, 0)^2 / 4k`, `k = 200`, which makes a fillet instead of a corner.

**Backrest wave**
- Height `b(x) = H * (1 - cos(pi u)) / 2`, where `u` runs 0 to 1 up to the peak and 1 to 0 after it.
- It starts near the tip and ends where the planter hole begins.
- Lean `= b * tan(15 degrees)`.
- The front and back faces are Bezier curves, `P(t)`, found by De Casteljau's repeated interpolation.

**Underside**
- Flat under the seat: `z = 450 - 120`.
- Cone under the pod: `z = 0.68 * 450 * (rho - 0.6R) / (0.4R)`, not below 0, with `rho = sqrt((x - cx)^2 + y^2)`.
- The two are joined with a smooth minimum.

**Planter hole**
- Half chord `c = sqrt(rn^2 - d^2)`, where `d = max(|x - cx| - t/2, 0)` is the plate face nearest the centre. The notch goes down to 150 mm above the floor.

## Algorithm

1. Read the six sliders and check their ranges.
2. Work out `rn`, `R`, `cx` and where the backrest starts, peaks and ends.
3. Place the slat centres along the length.
4. At each centre, find the half width, backrest height and underside.
5. Draw the closed outline: underside, back face, crest, front face, seat, planter notch, front edge.
6. Notch the underside where the slat sits on the support beam.
7. Remove points that move the outline by less than 0.25 mm.
8. Extrude each outline by the slat thickness into a closed solid.
9. Build the liner, leg, grass and trunk.
10. Turn each outline to its most compact angle that fits a sheet, and pack the sheets row by row.
11. Convert to the document units and output.

## Checks done

- No slat outline crosses itself at the slider extremes, and every part fits a 2440 x 1220 sheet.
- All slats are valid closed solids in six test combinations.
- Slats do not clash with the liner or the support beam.

## Before fabrication

This is a design model, not a construction drawing.

- **Slats are not joined.** Spacers, threaded rods and their holes are not designed.
- **Structure is not checked.** The seat floats between the leg and the pod, and a tall backrest leans behind a narrow leg. Have strength and tipping checked.
- **Planter** needs a waterproof liner and drainage, and 300 mm of soil may be too shallow for a tree.
- **Sheet use** is high (17 sheets at default values) because parts are packed by bounding box. Nesting software will do better.
- DXF outlines have no allowance for the cutter's width.
