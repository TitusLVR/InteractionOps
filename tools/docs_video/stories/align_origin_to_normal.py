import math

import bmesh
import bpy
from kit import BODY, DARK, LIFT, activate, box, hide_cursor, obj_from
from mathutils import Matrix, Vector

META = {"op": "iops.mesh_align_origin_to_normal", "title": "Align Origin to Face Normal", "poster": 0.53}
ORANGE = (0.85, 0.52, 0.25, 1)
SLOPE = math.radians(48)
OUT = Vector((0, -math.sin(SLOPE), math.cos(SLOPE)))        # out of the slanted front
UP = Vector((0, math.cos(SLOPE), math.sin(SLOPE)))          # up the slant
FACE = Vector((0, -0.55, 0.95 + LIFT))                      # center of the cartridge's front
FRAME = Matrix.Translation(FACE) @ Matrix((Vector((1, 0, 0)), UP, OUT)).transposed().to_4x4()
DEPTH = 0.8


def scene(rec):
    # the body: two cheeks with the slot between them
    a = FACE - OUT * 0.06
    bm = bmesh.new()
    for x0, x1 in ((-1.25, -0.56), (0.56, 1.25)):
        pts = []
        for y in (-1.15, 0.3):                              # the slant, as a line through `a`
            pts.append((y, a.z + (y - a.y) * UP.z / UP.y))
        outline = [(-1.15, LIFT), (-1.15, pts[0][1]), (0.3, pts[1][1]), (1.0, pts[1][1]), (1.0, LIFT)]
        verts = [[bm.verts.new((x, y, z)) for y, z in outline] for x in (x0, x1)]
        bm.faces.new(verts[0])
        bm.faces.new(verts[1])
        for i in range(5):
            bm.faces.new((verts[0][i], verts[0][(i + 1) % 5], verts[1][(i + 1) % 5], verts[1][i]))
    obj_from(bm, "Body", BODY)

    def on_side(u, w):                                      # up the slant, out of it -> y, z
        p = FACE + UP * u + OUT * w
        return p.y, p.z

    d, foot, top = -DEPTH - 0.1, on_side((-1.12 - a.y) / UP.y, -0.06), on_side(0.95, -0.06)
    outline = [(foot[0], LIFT), foot, on_side(-0.3, -0.06), on_side(-0.3, d), on_side(0.3, d), on_side(0.3, -0.06),
               top, (0.97, top[1]), (0.97, LIFT)]
    fill = bmesh.new()                                      # everything around the slot
    verts = [[fill.verts.new((x, y, z)) for y, z in outline] for x in (-0.56, 0.56)]
    fill.faces.new(verts[0])
    fill.faces.new(verts[1])
    for i in range(len(outline)):
        k = (i + 1) % len(outline)
        fill.faces.new((verts[0][i], verts[0][k], verts[1][k], verts[1][i]))
    obj_from(fill, "Slot", DARK)

    bm = box(-0.54, 0.54, -0.29, 0.29, -DEPTH, -0.05)
    box(-0.62, 0.62, -0.36, 0.36, -0.05, 0, bm)
    for x in (-0.36, -0.12, 0.12, 0.36):
        box(x - 0.07, x + 0.07, -0.18, 0.18, -DEPTH - 0.05, -DEPTH, bm)
    bm.transform(FRAME)
    cart = obj_from(bm, "Cartridge", ORANGE)                # transforms applied: the origin is far from the part
    activate(cart)
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    rec.space.show_gizmo_object_translate = True
    bpy.context.scene.transform_orientation_slots[0].type = "LOCAL"
    rec.look((0.2, -0.55, 0.95), 7.0, -48, 26)


def pull(rec, start, axis, by, seconds):
    """G, Z: move along the object's own Z (the orientation is set to Local) with the mouse."""
    yield from rec.move(rec.point(start + axis * 0.1), 0.6)
    yield from rec.wait(0.2)
    yield from rec.key("G", after=0.25)
    yield from rec.key("Z", after=0.3)
    yield from rec.move(lambda k: rec.point(start + axis * (0.1 + by * k)), seconds)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.3)


def play(rec):
    up = Vector((0, 0, 1))
    rec.mouse = list(rec.point((0.9, -2.4, 0)))
    rec.step("Origin in the wrong place", "The cartridge sits at a slant, but its origin is down in the floor "
             "and its axes are the world's.")
    yield from rec.wait(1.7)
    rec.step("Pick a face", "F3 goes to face select. This face will give the new origin and the new axes.",
             ["F3", "LMB"])
    yield from rec.key("F3", after=0.2)
    yield from rec.move(rec.point(FACE), 0.7)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.6)
    rec.step("Align the origin", "It jumps to the face. Z points straight out, X follows the longest edge. The part "
             "itself does not move.", ["Alt + F5"])
    yield from rec.key("F5", "Alt + F5", alt=True, after=1.5)
    rec.step("Slide it out of the slot", "With the Local orientation, G and Z now move it exactly along the slot.", ["G", "Z"])
    yield from pull(rec, FACE, OUT, 1.35, 1.2)
    yield from rec.wait(0.5)
    rec.step("The slant is now a rotation", "Alt + R clears it, and the part is square to the world.", ["Alt + R"])
    yield from rec.key("R", "Alt + R", alt=True, after=0.9)
    yield from pull(rec, FACE + OUT * 1.35, up, LIFT + DEPTH + 0.05 - (FACE + OUT * 1.35).z, 0.8)
    yield from rec.move(rec.point((0.9, -2.9, 0)), 0.5)
    rec.space.show_gizmo_object_translate = False
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    yield from rec.orbit(35, 2.0)
    yield from rec.wait(0.8)
