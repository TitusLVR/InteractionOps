
import bmesh
import bpy
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, prism, smooth
from nonplanar_overlay import counter_on, grab

META = {"op": "iops.mesh_zfight_overlay", "title": "Z-Fight Overlay", "poster": 0.27}
ORANGE = (0.85, 0.52, 0.25, 1)
TOP = 0.28                          # the deck
CELL = 1.1
HATCH = (-0.55, -0.55)
VALVE = (0.95, 0.35)


def scene(rec):
    bm = bmesh.new()
    xs, ys = [-1.65 + CELL * i for i in range(4)], [-CELL + CELL * j for j in range(3)]
    grid = {(i, j, z): bm.verts.new((xs[i], ys[j], z)) for i in range(4) for j in range(3) for z in (0, TOP)}
    for i in range(3):
        for j in range(2):
            for z in (0, TOP):
                bm.faces.new([grid[i + a, j + b, z] for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))])
    rim = [(0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2), (2, 2), (1, 2), (0, 2), (0, 1)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((grid[*a, 0], grid[*b, 0], grid[*b, TOP], grid[*a, TOP]))
    obs = [obj_from(bm, "Deck", BODY, (0, 0, LIFT))]
    # a hatch sunk into the deck, its top in the plane of the deck
    s, c = 0.4, 0.1
    bm = prism([(-s, -s + c), (-s + c, -s), (s - c, -s), (s, -s + c), (s, s - c), (s - c, s), (-s + c, s), (-s, s - c)],
               -0.16, 0, axis="Z")
    obs.append(obj_from(bm, "Hatch", ORANGE, (HATCH[0] - 0.55, HATCH[1], TOP + LIFT)))
    # a crate that only stands on the deck
    bm = box(-0.26, 0.26, -0.22, 0.22, 0, 0.3)
    box(-0.29, 0.29, -0.25, 0.25, 0.3, 0.38, bm)
    obs.append(obj_from(bm, "Crate", DARK, (-1.05, 0.55, TOP + LIFT)))
    # a valve, every face of it twice
    bm = lathe([(0, 0), (0.34, 0), (0.34, 0.09), (0.2, 0.09), (0.2, 0.5), (0.3, 0.5), (0.3, 0.6), (0, 0.6)], 20)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
    valve = obj_from(bm, "Valve", STEEL, (*VALVE, TOP + LIFT))
    bpy.context.view_layer.update()
    smooth(valve)
    obs.append(valve)
    for ob in obs:
        ob.data.uv_layers.new(name="UVMap")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obs[1]
    hide_cursor()
    counter_on()
    rec.look((-0.05, 0, 0.25), 5.3, 20, 36)


def play(rec):
    rec.mouse = list(rec.point((0.3, -2.0, 0)))
    rec.step("Flicker", "The hatch and the deck share one plane, so the viewport cannot decide which one is in front.")
    yield from rec.orbit(-9, 1.8)
    rec.step("Faces that fight", "The overlay marks faces that lie in one plane and overlap. The crate only stands on the "
             "deck, so it stays clean.")
    rec.run("iops.mesh_zfight_overlay", "iOps Pie › Z-Fight Overlay")
    yield from rec.wait(2.2)
    rec.step("Move it apart", "Lift the hatch a little. When the move ends, both highlights are gone.", ["G", "Z"])
    top = (HATCH[0] - 0.55, HATCH[1], TOP + LIFT)
    yield from rec.move(rec.point(top), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.3)
    yield from grab(rec, "Z", top, (*top[:2], top[2] + 0.06), 0.8, after=0.8)
    rec.step("And this one?", "Nothing to see from outside: each face of the valve is there twice. Select opens Edit Mode "
             "with them selected.", ["Select Z-Fighting Faces"])
    rec.run("iops.mesh_zfight_select", "iOps Pie › Select Z-Fighting Faces")
    yield from rec.wait(1.5)
    rec.step("Merge the doubles", "By Distance leaves one copy, and the counter is at zero.", ["M"])
    rec.chip("M › By Distance", 40)
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.mesh.remove_doubles()
    yield from rec.wait(1.1)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.wait(0.3)
    yield from rec.orbit(-30, 2.0)
    yield from rec.wait(0.7)
