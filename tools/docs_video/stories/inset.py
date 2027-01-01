import bpy
from kit import LIFT, edit, hide_cursor, obj_from, prism

META = {"op": "iops.mesh_inset", "title": "Inset", "poster": 0.55}
PLAN = [(-1.8, -1.2), (0.0, -1.2), (0.0, -0.5), (0.8, -0.5), (0.8, -1.2), (1.8, -1.2), (1.8, 1.2), (0.6, 1.2),
        (0.6, 0.5), (-0.6, 0.5), (-0.6, 1.2), (-1.8, 1.2)]


def scene(rec):
    ob = obj_from(prism(PLAN, 0.0, 0.7, axis="Z"), "House", location=(0, 0, LIFT))
    edit(ob, "FACE", lambda f: f.normal.z > 0.9)
    hide_cursor()
    rec.look((0.5, 0.2, 0.5), 9.0, 28, 40)


def play(rec):
    x, y = rec.point((-1.4, -2.2, 0))
    rec.mouse = [x, y]

    def drag(dx, seconds):
        return rec.move((rec.mouse[0] + dx, y), seconds)

    rec.step("Select a face", "Any outline works, inner corners included.")
    yield from rec.move(rec.mouse, 1.0)
    rec.step("Drag the thickness", "Every side moves in at the same speed.", ["Mouse"])
    rec.run("iops.mesh_inset", "iOps Pie › Inset")
    yield from rec.wait(0.4)
    yield from drag(140, 1.2)
    yield from rec.wait(0.3)
    rec.step("Go past the collapse", "Where two sides meet they merge into a ridge. Nothing flips, nothing overlaps.",
             ["Mouse"])
    yield from drag(60, 0.8)
    yield from drag(240, 1.8)
    yield from rec.wait(0.4)
    rec.step("Lift it", "Hold Ctrl and the mouse sets the depth: a hip roof in one drag.", ["Ctrl + Mouse", "LMB"])
    rec.chip("Ctrl + Mouse", 50)
    rec.mods["ctrl"] = True
    yield from drag(180, 1.4)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.5)
    rec.mods["ctrl"] = False
    yield from rec.orbit(20, 1.0)

    rec.step("Many faces at once", "Now all the walls. By default they inset as one band.")
    bpy.ops.mesh.select_all(action="DESELECT")
    edit_walls()
    yield from rec.move((x + 200, y), 0.9)
    rec.run("iops.mesh_inset", "iOps Pie › Inset")
    yield from rec.wait(0.3)
    yield from drag(50, 0.8)
    rec.step("Each face on its own", "I switches to individual faces. Ctrl again, this time inwards.",
             ["I", "Ctrl + Mouse"])
    yield from rec.key("I", after=0.7)
    rec.chip("Ctrl + Mouse", 40)
    rec.mods["ctrl"] = True
    yield from drag(-45, 1.0)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    rec.mods["ctrl"] = False
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-50, 2.4)
    yield from rec.wait(0.7)


def edit_walls():
    import bmesh
    me = bpy.context.edit_object.data
    bm = bmesh.from_edit_mesh(me)
    for f in bm.faces:
        if abs(f.normal.z) < 0.01:
            f.select_set(True)
    bmesh.update_edit_mesh(me)
