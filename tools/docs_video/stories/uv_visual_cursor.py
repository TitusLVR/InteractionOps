import bmesh
import bpy
import editors
from kit import DARK, LIFT, box, edit, hide_cursor, obj_from

META = {"op": "iops.uv_visual_cursor", "title": "UV Visual Cursor", "poster": 0.72}
K = 0.25                        # UV units per meter
BAY = (0.80, 1.40)              # one module, w x h
SIGN = (2.56, 0.56)
GAP = 0.08
Z0 = 0.12
BAYS = ((0.06, 0.12), (0.38, 0.22), (0.70, 0.05))       # lower left corners in the UVs: three heights
PLATE = (0.18, 0.665)
TEXT = 0.082                    # height of the letters


def painted(ob, color):
    mat = bpy.data.materials.new(ob.name)
    mat.diffuse_color = color
    ob.data.materials.append(mat)
    return ob


def scene(rec):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    def panel(x, z, w, h, at, mirrored=False, cut=0.0):
        pts = [(0, 0), (w, 0), (w, h - cut), (w - cut, h), (0, h)] if cut else [(0, 0), (w, 0), (w, h), (0, h)]
        f = bm.faces.new([bm.verts.new((x + a, 0, z + b)) for a, b in pts])
        for lp, (a, b) in zip(f.loops, pts):
            lp[uv].uv = (at[0] + (w - a if mirrored else a) * K, at[1] + b * K)

    for i, at in enumerate(BAYS):
        panel(i * (BAY[0] + GAP), Z0, *BAY, at)
    top = Z0 + BAY[1] + GAP
    panel(0, top, *SIGN, PLATE, mirrored=True, cut=0.16)
    skin = obj_from(bm, "Modules", (1, 1, 1, 1), (0, 0, LIFT))
    if skin.data.polygons[0].normal.y > 0:
        skin.data.flip_normals()

    px = editors.checker()
    n = px.shape[0]
    v0, v1 = (round((PLATE[1] + d) * n) for d in (-0.012, SIGN[1] * K + 0.012))
    px[v0:v1] = (0.12, 0.14, 0.18)
    wide = len("TURN OFF") * 6 * round(TEXT * n / 7) / n
    editors.stencil(px, "TURN OFF", PLATE[0] + (SIGN[0] * K - wide) / 2 + 0.006,
                    PLATE[1] + (SIGN[1] * K - TEXT) / 2, TEXT, (0.95, 0.72, 0.20))
    rec.image = editors.to_image(px * 0.5, "Dark checker")
    editors.textured(skin, editors.to_image(px))

    g, w = 0.01, SIGN[0]
    bm = box(-0.10, w + 0.10, 0.03, 0.95, 0.05, top + SIGN[1] + 0.08)
    for x0, x1 in ((-0.10, -0.03), (w + 0.03, w + 0.10)):
        box(x0, x1, -0.06, 0.03, 0.05, top + SIGN[1] + 0.08, bm)
    for i in range(3):
        x = i * (BAY[0] + GAP)
        box(x + g, x + BAY[0] - g, g, 0.03, Z0 + g, Z0 + BAY[1] - g, bm)
    box(g, w - 0.17, g, 0.03, top + g, top + SIGN[1] - g, bm)
    for x in (0.0, w):
        for y in (0.12, 0.83):
            box(x - 0.08, x + 0.08, y - 0.08, y + 0.08, 0, 0.05, bm)
    painted(obj_from(bm, "Rack", DARK, (0, 0, LIFT)), (0.24, 0.29, 0.36, 1))
    rec.space.shading.color_type = "TEXTURE"
    bpy.context.preferences.view.show_tooltips = False
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    edit(skin, "FACE")
    hide_cursor()
    editors.open(rec, "UV", 0.56)


def off(p, dx, dy):
    return (p[0] + dx, p[1] + dy)


def play(rec):
    yield from editors.settle(rec)
    editors.frame_uv(rec, (0.5, 0.4355), 930, rec.image)
    rec.look((1.28, 0.3, 1.12), 5.3, 20, 14)
    rec.mouse = list(rec.uv(0.62, 0.42))
    plate = (PLATE[0] + SIGN[0] * K / 2, PLATE[1] + SIGN[1] * K / 2)

    rec.step("Nine snap points", "The selection gets a cage: corners, edge middles, center. A click puts the 2D cursor "
             "on the highlighted one.", ["F4", "LMB"])
    yield from rec.wait(0.5)
    yield from rec.move(rec.uv(BAYS[0][0] + 0.1, BAYS[0][1] + 0.2), 0.7)
    yield from rec.wait(0.1)
    yield from rec.click(after=0.3)
    yield from rec.hotkey("F4", "F4", after=0.3)
    yield from rec.move(off(rec.uv(BAYS[0][0] + 0.2, BAYS[0][1] + 0.175), 14, 8), 0.5)
    yield from rec.move(off(rec.uv(BAYS[0][0] + 0.2, BAYS[0][1] + 0.35), 14, 10), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.6)

    rec.step("Drag to flip", "The label is mirrored on the model. Drag from the center: the long line is the "
             "mirror, the arrow picks U or V.", ["LMB drag"])
    yield from rec.move(off(rec.uv(*plate), 60, 30), 0.7)
    yield from rec.click(after=0.3)
    yield from rec.hotkey("F4", "F4", after=0.2)
    yield from rec.move(off(rec.uv(*plate), 6, 4), 0.4)
    yield from rec.wait(0.3)
    yield from rec.press("LMB drag")
    yield from rec.move(off(rec.uv(*plate), 190, 24), 0.8)
    yield from rec.wait(0.4)
    yield from rec.release()
    yield from rec.wait(0.9)
    yield from rec.hotkey("ESC", "Esc", after=0.2)

    rec.step("Align the islands", "An edge middle moves every selected island along one axis only. The stripe is level, "
             "the spacing stays.", ["Shift + LMB"])
    for i, (u, v) in enumerate(BAYS):
        yield from rec.move(rec.uv(u + 0.1, v + 0.2), 0.45)
        rec.mods["shift"] = i > 0
        yield from rec.click("Shift + LMB" if i else "LMB", after=0.1)
        rec.mods["shift"] = False
    yield from rec.hotkey("F4", "F4", after=0.3)
    yield from rec.move(off(rec.uv(0.48, 0.05), 8, -10), 0.6)
    yield from rec.wait(0.3)
    rec.mods["shift"] = True
    yield from rec.click("Shift + LMB", after=0.9)
    rec.mods["shift"] = False

    rec.step("Or to the tile", "While Alt is held, the cage is the UDIM tile under the mouse. Here the islands drop to "
             "its lower edge.", ["Alt", "Shift + LMB"])
    yield from rec.hold("LEFT_ALT", "Alt", 0.7)
    yield from rec.move(off(rec.uv(0.5, 0.0), 8, 10), 0.6)
    yield from rec.wait(0.3)
    rec.mods["shift"] = True
    yield from rec.click("Alt + Shift + LMB", after=0.8)
    rec.mods["shift"] = False
    yield from rec.let_go("LEFT_ALT", "Alt")
    yield from rec.hotkey("ESC", "Esc", after=0.2)

    rec.step("Readable and level", "Esc leaves the tool and keeps the edits as one undo step.", ["Esc"])
    editors.deselect()
    yield from rec.orbit(-30, 1.7)
    yield from rec.wait(0.8)
