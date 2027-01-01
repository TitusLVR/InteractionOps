import bmesh
import bpy
import editors
from kit import DARK, LIFT, STEEL, box, edit, hide_cursor, lathe, obj_from, smooth
from mathutils import Matrix

META = {"op": "iops.uv_drag_snap_uv", "title": "Drag Snap UV", "poster": 0.9}
W, D, H = 1.6, 1.2, 1.6         # the cabinet; 0.25 UV units per meter
FOOT = 0.12
# island: lower left corner at the start, size
FRONT, SIDE, TOP, DOOR = (0.04, 0.04), (0.49, 0.45), (0.05, 0.53), (0.82, 0.16)
SIZE = {"front": (0.40, 0.40), "side": (0.30, 0.40), "top": (0.40, 0.30), "door": (0.16, 0.40)}


def painted(ob, color):
    mat = bpy.data.materials.new(ob.name)
    mat.diffuse_color = color
    ob.data.materials.append(mat)
    return ob


def scene(rec):
    z0, z1 = FOOT, FOOT + H
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    quads = {
        "front": [(0, 0, z0), (W, 0, z0), (W, 0, z1), (0, 0, z1)],
        "side": [(W, 0, z0), (W, D, z0), (W, D, z1), (W, 0, z1)],
        "top": [(0, 0, z1), (W, 0, z1), (W, D, z1), (0, D, z1)],
        "door": [(-0.74, 0, z0), (-0.10, 0, z0), (-0.10, 0, z1), (-0.74, 0, z1)]}
    for (name, pts), (u, v) in zip(quads.items(), (FRONT, SIDE, TOP, DOOR)):
        f = bm.faces.new([bm.verts.new(p) for p in pts])
        w, h = SIZE[name]
        for lp, (a, b) in zip(f.loops, ((0, 0), (w, 0), (w, h), (0, h))):
            lp[uv].uv = (u + a, v + b)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    skin = obj_from(bm, "Panels", (1, 1, 1, 1), (0, 0, LIFT))
    px = editors.checker()
    rec.image = editors.to_image(px * 0.45, "Dark checker")         # behind the UVs, so that the lines are easy to see
    editors.textured(skin, editors.to_image(px))
    g = 0.01
    bm = box(g, W - g, g, D - g, z0 - 0.02, z1 - g)
    box(-0.74, -0.10, g, D - g, z0 - 0.02, z1 - g, bm)
    box(-0.10, g, 0.06, D - 0.06, z0, z1 - 0.06, bm)
    for x in (-0.62, W - 0.12):
        for y in (0.12, D - 0.12):
            box(x - 0.07, x + 0.07, y - 0.07, y + 0.07, 0, z0, bm)
    painted(obj_from(bm, "Body", DARK, (0, 0, LIFT)), (0.24, 0.29, 0.36, 1))
    knob = obj_from(lathe([(0, 0), (0.07, 0), (0.07, 0.05), (0.05, 0.09), (0, 0.09)], 32), "Knob", STEEL)
    knob.matrix_world = Matrix.Translation((-0.22, 0, 1.05 + LIFT)) @ Matrix.Rotation(1.5708, 4, "X")
    smooth(painted(knob, (0.75, 0.77, 0.80, 1)))
    rec.space.shading.color_type = "TEXTURE"
    bpy.context.preferences.view.show_tooltips = False
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    edit(skin, "FACE")
    hide_cursor()
    editors.open(rec, "UV", 0.56)


def pick(rec, at, after=0.25):
    yield from rec.move(rec.uv(*at), 0.55)
    yield from rec.wait(0.15)
    yield from rec.click(after=after)


def corner(name, at, x, y):
    return at[0] + SIZE[name][0] * x, at[1] + SIZE[name][1] * y


def near(rec, at, dx=10, dy=10):
    x, y = rec.uv(*at)
    return (x + dx, y + dy)


def play(rec):
    yield from editors.settle(rec)
    editors.frame_uv(rec, (0.5, 0.395), 1000, rec.image)
    rec.look((0.52, 0.45, 0.86), 5.3, 38, 26, lens=65)
    rec.mouse = list(rec.uv(0.55, 0.3))
    rec.step("Panels that do not match", "The stripe should run around the cabinet. Each panel is its own UV island.")
    yield from rec.wait(1.0)
    yield from pick(rec, corner("side", SIDE, 0.6, 0.6))

    rec.step("Corner to corner", "Click a corner of the selected island, then the corner where it belongs.", ["D", "LMB"])
    yield from rec.hotkey("D", "D", after=0.3)
    yield from rec.move(near(rec, SIDE), 0.6)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.3)
    yield from rec.move(near(rec, corner("front", FRONT, 1, 0)), 0.8)
    yield from rec.wait(0.4)
    yield from rec.click(after=0.9)

    rec.step("Only one axis", "Y instead of the second click moves along V only. The stripe lines up, the island stays "
             "in its column.", ["Y"])
    yield from pick(rec, corner("door", DOOR, 0.5, 0.6))
    yield from rec.hotkey("D", "D", after=0.2)
    yield from rec.move(near(rec, DOOR), 0.5)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.2)
    yield from rec.move(near(rec, corner("side", (0.44, 0.04), 1, 0), -10), 0.6)
    yield from rec.wait(0.3)
    yield from rec.hotkey("Y", "Y", after=0.9)

    rec.step("Mark the place", "4 puts the 2D cursor on a UV point.", ["4"])
    yield from rec.hotkey("D", "D", after=0.1)
    yield from rec.move(near(rec, corner("front", FRONT, 0, 1)), 0.7)
    yield from rec.wait(0.3)
    yield from rec.hotkey("FOUR", "4", after=0.5)
    rec.step("Bring the island there", "1 moves the selection: the highlighted corner lands on the 2D cursor.", ["1"])
    yield from pick(rec, corner("top", TOP, 0.7, 0.5))
    yield from rec.hotkey("D", "D", after=0.1)
    yield from rec.move(near(rec, TOP), 0.6)
    yield from rec.wait(0.3)
    yield from rec.hotkey("ONE", "1", after=0.9)

    rec.step("One stripe", "The pattern runs over the edges of the cabinet.")
    editors.deselect()
    yield from rec.orbit(12, 1.6)
    yield from rec.wait(0.8)
