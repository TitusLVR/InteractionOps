import math

import bmesh
import bpy
import editors
from kit import DARK, LIFT, box, hide_cursor, lathe, obj_from, smooth
from mathutils import Matrix

META = {"op": "iops.call_pie_node", "title": "Node Editor Pie", "poster": 0.97}
Z = 0.55                        # axis of the pipe


def along_x(profile, x, segments=64):
    bm = lathe(profile, segments)
    bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, 0, Z))
    return bm


def flange(x, r=0.48, h=0.07):
    return along_x([(0.2, -h), (r - 0.02, -h), (r, -h + 0.02), (r, h - 0.02), (r - 0.02, h), (0.2, h)], x)


def shader(nodes, label, y, color, metallic, rough):
    n = nodes.new("ShaderNodeBsdfPrincipled")
    n.name = n.label = label
    n.location = (-70, y)
    for s in n.inputs:
        s.hide = True               # a collapsed node keeps the height of its visible sockets
    n.hide = True
    n.inputs["Base Color"].default_value = (*color, 1)
    n.inputs["Metallic"].default_value = metallic
    n.inputs["Roughness"].default_value = rough
    return n


def scene(rec):
    bm = along_x([(0.2, -1.9), (0.3, -1.9), (0.3, 1.9), (0.2, 1.9)], 0)
    parts = [obj_from(bm, "Pipe")]
    for x in (-1.9, -0.55, 0.55, 1.9):
        parts.append(obj_from(flange(x), "Flange"))
    parts.append(obj_from(along_x([(0.2, -0.45), (0.3, -0.45), (0.42, -0.25), (0.42, 0.25), (0.3, 0.45), (0.2, 0.45)], 0),
                          "Body"))
    for ob in parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    pipe = parts[0]
    smooth(pipe, 30)
    bm = bmesh.new()
    for x in (-1.25, 1.25):
        box(x - 0.14, x + 0.14, -0.4, 0.4, 0, 0.27, bm)
    rest = obj_from(bm, "Rests", DARK, (0, 0, LIFT))
    mat = bpy.data.materials.new("Rests")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.06, 0.08, 1)
    rest.data.materials.append(mat)

    mat = bpy.data.materials.new("Worn paint")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    coord = nt.nodes.new("ShaderNodeTexCoord")
    coord.location = (-800, -90)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-420, -90)
    noise.inputs["Scale"].default_value = 4
    noise.inputs["Detail"].default_value = 6
    for name in ("Roughness", "Lacunarity", "Distortion"):
        noise.inputs[name].hide = True
    paint = shader(nt.nodes, "Paint", 20, (0.85, 0.22, 0.03), 0.0, 0.45)
    metal = shader(nt.nodes, "Bare metal", -25, (0.30, 0.32, 0.35), 1.0, 0.30)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.location = (230, -90)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, -90)
    for s in out.inputs[1:]:
        s.hide = True
    nt.links.new(coord.outputs["Generated"], noise.inputs["Vector"])
    nt.links.new(noise.outputs[0], mix.inputs[0])
    nt.links.new(paint.outputs[0], mix.inputs[1])
    nt.links.new(metal.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    for n in nt.nodes:
        n.select = False
    pipe.data.materials.append(mat)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = pipe
    bpy.context.preferences.view.show_tooltips = False
    hide_cursor()
    editors.open(rec, "SHADER", 0.64, "BOTTOM")


def off(p, dx, dy):
    return (p[0] + dx, p[1] + dy)


def pie(rec, dx, dy):
    """The pie at the mouse, then a slot in the direction (dx, dy) in pixels."""
    yield from rec.hotkey("Q", "Ctrl + Alt + Shift + Q", after=0.55, ctrl=True, alt=True, shift=True)
    yield from rec.move(off(rec.mouse, dx, dy), 0.4)
    yield from rec.wait(0.25)
    yield from rec.click(after=0.15)


def drop(rec, x, y):
    """The new node hangs on the pointer: bring its corner to (x, y) and click."""
    new = rec.editor.spaces.active.edit_tree.nodes.active
    a, b = rec.node(*new.location), rec.node(x, y)
    yield from rec.move(off(rec.mouse, b[0] - a[0], b[1] - a[1]), 0.5)
    yield from rec.wait(0.15)
    yield from rec.click(after=0.3)


def field(rec, down, count, up=True):
    """Ctrl + Wheel over a field of the active node, `down` units below its upper edge."""
    new = rec.editor.spaces.active.edit_tree.nodes.active
    yield from rec.move(rec.node(new.location.x + new.width * 0.6, new.location.y - down), 0.38)
    yield from rec.wait(0.15)
    yield from rec.wheel(count, up=up, every=0.14, after=0.25, ctrl=True)


def play(rec):
    yield from editors.settle(rec)
    yield from editors.steady(rec, story(rec))


def story(rec):
    sh = rec.space.shading
    sh.type = "MATERIAL"
    sh.studiolight_background_alpha = 0
    editors.frame_nodes(rec, -640, 560, 60)
    rec.look((0, 0, 0.5), 6.6, 14, 16)
    rec.mouse = list(rec.node(-240, -250))
    rec.step("Paint over bare metal", "A noise mixes the two shaders. So far everything is a soft blend.")
    yield from rec.wait(1.1)

    rec.step("The next node in one move", "Stand on a node, press the hotkey, pick a direction. Map Range lands inside "
             "the wire, connected on both sides.", ["Ctrl + Alt + Shift + Q"])
    yield from rec.move(off(rec.node(-420, -90), 165, -14), 0.5)
    yield from rec.click(after=0.2)
    yield from pie(rec, 330, 0)
    yield from drop(rec, 20, -90)
    rec.step("Tighten the range", "The soft blend turns into chips of paint.", ["Ctrl + Wheel"])
    yield from field(rec, 150, 5)
    yield from field(rec, 171, 4, up=False)

    rec.step("Another node, another pie", "Texture Coordinate offers Mapping, again inside the wire. X scale 4: even "
             "chips, no long streaks.")
    yield from editors.pan_nodes(rec, -370, 0.7)
    yield from rec.move(off(rec.node(-800, -90), 165, -14), 0.5)
    yield from rec.click(after=0.2)
    yield from pie(rec, -330, 0)
    yield from drop(rec, -610, 50)
    new = rec.editor.spaces.active.edit_tree.nodes.active
    yield from rec.move(rec.node(new.location.x + 84, new.location.y - 287), 0.5)
    yield from rec.wait(0.15)
    yield from rec.click("LMB", after=0.25)
    yield from rec.text("4")
    yield from rec.wait(0.5)

    rec.step("Slots with a setting", "This Math node arrives as Multiply: a slider for the wear.")
    yield from editors.pan_nodes(rec, 370, 0.7)
    yield from rec.move(off(rec.node(-420, -90), 165, -14), 0.5)
    yield from rec.click(after=0.2)
    yield from pie(rec, 0, 250)
    yield from drop(rec, -200, -90)
    yield from field(rec, 124, 5)
    yield from rec.orbit(-12, 1.0)
    yield from rec.wait(0.6)
