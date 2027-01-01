import math
import time

import bmesh
import bpy
from kit import BODY, LIFT, STEEL, box, hide_cursor, lathe, obj_from, smooth
from mathutils import Matrix
from nonplanar_overlay import counter_on

META = {"op": "iops.mesh_hidden_faces_overlay", "title": "Hidden Faces Overlay", "poster": 0.3}
ORANGE = (0.85, 0.52, 0.25, 1)
Z = 0.62                            # axis of the motor and the pipe


def along_x(profile, segments, at):
    """Closed (r, x) profile turned around an X axis through `at`."""
    bm = lathe(profile, segments)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    bm.transform(Matrix.Translation(at) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    return bm


def scene(rec):
    bm = box(-0.75, 0.75, -0.6, 0.6, 0.0, 1.15)
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.1], offset=0.14,
                    segments=1, affect="EDGES")
    wall = [bm.verts.new(co) for co in ((-0.6, 0.35, 0.1), (0.6, 0.35, 0.1), (0.6, 0.35, 0.5), (-0.6, 0.35, 0.5))]
    bm.faces.new(wall)                                  # a wall left over inside
    obs = [obj_from(bm, "Gearbox", BODY, (0, 0, LIFT))]
    # the motor: a flange outside, the body and the shaft run into the gearbox
    obs.append(obj_from(along_x([(0, -0.5), (0.13, -0.5), (0.13, -0.2), (0.3, -0.2), (0.3, 0.0), (0.3, 0.35), (0.42, 0.35),
                                 (0.42, 0.44), (0.34, 0.44), (0.34, 1.05), (0.26, 1.15), (0, 1.15)], 32,
                                (0, 0, 0)), "Motor", ORANGE, (0.4, 0, Z + LIFT)))
    # a pipe pushed through the other side
    obs.append(obj_from(along_x([(0, -1.5), (0.16, -1.5), (0.16, -0.75), (0.16, -0.35), (0, -0.35)], 24, (0, 0, 0)),
                        "Pipe", STEEL, (0, 0.1, Z + 0.18 + LIFT)))
    # a dome and bolts on top, sunk into the lid
    bm = lathe([(0, -0.3), (0.3, -0.3), (0.3, 0.0), (0.3, 0.12), (0.2, 0.22), (0, 0.22)], 32)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    for x in (-0.52, 0.52):
        for y in (-0.38, 0.38):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.08, radius2=0.08, depth=0.08,
                                  matrix=Matrix.Translation((x, y, 0.04)))
            bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.04, radius2=0.04, depth=0.3,
                                  matrix=Matrix.Translation((x, y, -0.15)))
    obs.append(obj_from(bm, "Lid parts", STEEL, (0, 0, 1.15 + LIFT)))
    bpy.context.view_layer.update()
    for ob in obs[1:]:
        smooth(ob)
    for ob in obs:
        ob.data.uv_layers.new(name="UVMap")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obs[1]
    hide_cursor()
    counter_on()
    rec.look((0.25, 0, 0.55), 5.2, 26, 26)


def play(rec):
    rec.mouse = list(rec.point((0.6, -1.9, 0)))
    rec.step("Parts pushed into each other", "The buried ends cost polygons and texture space, and nobody ever sees them.")
    yield from rec.wait(1.6)
    rec.step("Count them", "The overlay checks all visible objects together. The faces are inside, so only the counter "
             "shows them.")
    rec.run("iops.mesh_hidden_faces_overlay", "iOps Pie › Hidden Faces Overlay")
    yield from rec.wait(1.7)
    rec.step("In Front", "Draws them over everything. A face that is only half buried is not marked.", ["In Front"])
    rec.chip("iOps Pie › In Front", 40)
    bpy.context.preferences.addons["InteractionOps"].preferences.hidden_faces_in_front = True
    yield from rec.wait(1.8)
    rec.step("Live", "Pull the motor out: when the move stops, its faces are clear, because now they can be seen.", ["G", "X"])
    at = (1.2, -0.25, Z + 0.1)
    yield from rec.move(rec.point(at), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.3)
    yield from rec.key("G", "G", after=0.15)
    yield from rec.key("X", "X", after=0.2)
    m, a, b = list(rec.mouse), rec.point(at), rec.point((at[0] + 0.75, *at[1:]))
    yield from rec.move((m[0] + b[0] - a[0], m[1] + b[1] - a[1]), 0.7)
    for _ in range(32):                 # the overlay refreshes on a real timer
        time.sleep(0.03)
        yield
    yield from rec.move(m, 0.4)
    yield from rec.key("ESC", "Esc", after=0.1)
    for _ in range(14):
        time.sleep(0.05)
        yield
    rec.step("Select and delete", "Select opens Edit Mode with only the hidden faces selected. X-Ray shows them inside.",
             ["Select Hidden Faces", "Alt + Z", "X"])
    rec.run("iops.mesh_hidden_faces_select", "iOps Pie › Select Hidden Faces")
    yield from rec.wait(0.5)
    yield from rec.key("Z", "Alt + Z", alt=True, after=1.1)     # X-Ray
    rec.chip("X › Faces", 40)
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.mesh.delete(type="FACE")
    for _ in range(36):
        time.sleep(0.03)
        yield
    yield from rec.key("Z", "Alt + Z", alt=True, after=0.3)
    rec.step("Same from outside", "The counter is at zero, and the model looks as before.")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.wait(0.3)
    yield from rec.orbit(-45, 2.2)
    yield from rec.wait(0.7)
