import math
import time

import bmesh
import bpy
from align_between_two import along_y
from object_color import tube
from kit import LIFT, box, hide_cursor, lathe, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.call_panel_material_override", "title": "Material Override", "poster": 0.5}


def material(name, color, metallic=0.0, rough=0.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    return mat


def checker():
    mat = material("UV Checker", (1, 1, 1))
    nt = mat.node_tree
    uv = nt.nodes.new("ShaderNodeUVMap")
    tex = nt.nodes.new("ShaderNodeTexChecker")
    tex.inputs["Scale"].default_value = 24
    tex.inputs["Color1"].default_value = (0.85, 0.85, 0.85, 1)
    tex.inputs["Color2"].default_value = (0.09, 0.16, 0.24, 1)
    nt.links.new(tex.inputs["Vector"], uv.outputs["UV"])
    nt.links.new(nt.nodes["Principled BSDF"].inputs["Base Color"], tex.outputs["Color"])
    return mat


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    checker()
    material("Clay", (0.42, 0.27, 0.19), 0, 0.85)
    mats = {"paint": material("Yellow Paint", (0.85, 0.45, 0.03), 0, 0.35), "steel": material("Steel", (0.6, 0.62, 0.65), 1, 0.25),
            "rubber": material("Rubber", (0.02, 0.02, 0.022), 0, 0.7), "floor": material("Dark Metal", (0.12, 0.14, 0.17), 0.8, 0.5)}

    def add(bm, name, mat, loc=(0, 0, 0)):
        ob = obj_from(bm, name, location=loc)
        ob.data.materials.append(mats[mat])
        bpy.context.view_layer.update()
        smooth(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.cube_project(cube_size=2.0)
        bpy.ops.object.mode_set(mode="OBJECT")
        return ob

    bm = prism([(-1.15, 0.42), (1.15, 0.42), (1.15, 1.0), (0.95, 1.22), (-0.95, 1.22), (-1.15, 1.0)], -0.5, 0.5)
    add(bm, "Body", "paint", (0, 0, LIFT))
    bm = box(-0.95, 0.35, -0.54, -0.5, 0.56, 1.0)
    for i in range(7):
        box(-0.9 + 0.18 * i, -0.8 + 0.18 * i, -0.58, -0.54, 0.6, 0.96, bm)
    box(0.5, 1.0, -0.54, -0.5, 0.56, 1.0, bm)
    box(-1.05, 1.05, -0.4, 0.4, 0.3, 0.42, bm)
    add(bm, "Grille", "floor", (0, 0, LIFT))
    tank = add(along_y([(0, -0.85), (0.24, -0.85), (0.32, -0.77), (0.32, 0.77), (0.24, 0.85), (0, 0.85)], 48), "Tank", "steel")
    tank.matrix_world = Matrix.Translation((0, 0.05, 1.56 + LIFT)) @ Matrix.Rotation(math.pi / 2, 4, "Z")
    for d in tank.data.uv_layers[0].data:           # a bad unwrap: squeezed along the tank
        d.uv.y *= 0.12
    bm = box(-0.6, -0.48, -0.3, 0.3, 1.2, 1.42)
    box(0.48, 0.6, -0.3, 0.3, 1.2, 1.42, bm)
    add(bm, "Saddles", "floor", (0, 0, LIFT))
    for x in (-0.75, 0.75):
        for y in (-0.62, 0.62):
            add(along_y([(0.12, -0.1), (0.24, -0.12), (0.32, -0.09), (0.34, 0.0), (0.32, 0.09), (0.24, 0.12), (0.12, 0.1)],
                        48), "Wheel", "rubber", (x, y, 0.34 + LIFT))
        add(along_y([(0, -0.06), (0.1, -0.13), (0.13, -0.06), (0.13, 0.9), (0, 0.9)], 32), "Hub", "steel",
            (x, -0.62, 0.34 + LIFT))
    for y in (-0.53, 0.53):
        add(tube([(-1.07, y, 0.5), (-1.07, y, 2.02), (1.07, y, 2.02), (1.07, y, 0.5)], r=0.045, flange=0.05, bend=0.2),
            "Frame", "floor", (0, 0, LIFT))
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    bpy.context.preferences.view.ui_scale = 1.2
    rec.space.shading.type = "MATERIAL"
    rec.look((1.5, 0, 0.85), 7.3, -28, 18)


def warm_up():
    """Compile every shader before the first frame."""
    layer = bpy.context.view_layer
    for mat in [*bpy.data.materials, None]:
        layer.material_override = mat
        end = time.time() + 1.0
        while time.time() < end or bpy.app.is_job_running("SHADER_COMPILATION"):
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
            time.sleep(0.05)


def at(x, top):
    """A place in the popup, from the top left corner of the area."""
    return (x, 1080 - top)


def press(rec, p, after=0.5, seconds=0.6):
    yield from rec.move(p, seconds)
    yield from rec.wait(0.2)
    yield from rec.click(after=after)


CLAY, STEEL, CHECKER = at(1458, 339), at(1458, 445), at(1458, 480)


def play(rec):
    warm_up()
    rec.mouse = [1300, 300]
    rec.step("Four materials", "One list shows every material in the file. A click puts it on everything you see.",
             ["Material Override"])
    yield from rec.wait(0.9)
    yield from rec.move((1450, 900), 0.6)
    rec.run("iops.call_panel_material_override", "iOps Pie › Material Override")
    yield from rec.wait(1.0)
    rec.step("Clay", "Only the shape is left, for a look at the form or a quick clay render.", ["LMB"])
    yield from press(rec, CLAY, 1.6)
    rec.step("UV checker", "Squares everywhere, but long stripes on the tank: its UVs are squeezed.", ["LMB"])
    yield from press(rec, CHECKER, 1.8)
    rec.step("Any material works", "Polished steel on all parts shows how the light runs over them.", ["LMB"])
    yield from press(rec, STEEL, 1.5)
    rec.step("Clear", "Every part has its own material again, nothing was reassigned. The override belongs to the view "
             "layer, so another layer can keep its own.", ["Clear"])
    yield from press(rec, at(1490, 98), 1.0)
    yield from rec.key("ESC", "Esc", after=0.3)
    yield from rec.orbit(-25, 2.0)
    yield from rec.wait(0.8)
