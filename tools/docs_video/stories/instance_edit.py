import math

import bpy
from align_between_two import select
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.instance_edit_start", "title": "Edit Instance", "poster": 0.95}
ORANGE = (0.85, 0.52, 0.25, 1)
# header buttons, from the top left corner of the area
START = STOP = (1281, 27)
NESTED = (1371, 27)
# place, turn, scale of the posts
POSTS = [((-1.9, -0.9, 0.1), 10, 1.0), ((-0.3, -1.15, 0.1), 35, 1.25), ((-1.9, 0.75, 0.1), -35, 1.0),
         ((-0.45, 0.95, 0.4), -10, 1.0), ((1.0, 0.95, 0.7), 20, 1.0)]
EDITED = 1


def collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def into(coll, ob):
    """Move an object into a collection; its color becomes a material, since instances show no object colors."""
    mat = bpy.data.materials.new(ob.name)
    mat.diffuse_color = ob.color
    ob.data.materials.append(mat)
    for c in ob.users_collection:
        c.objects.unlink(ob)
    coll.objects.link(ob)
    return ob


def instance(name, coll, parent, location, turn=0.0, scale=1.0):
    e = bpy.data.objects.new(name, None)
    e.instance_type = "COLLECTION"
    e.instance_collection = coll
    e.empty_display_size = 0.12
    e.location = location
    e.rotation_euler.z = math.radians(turn)
    e.scale = (scale,) * 3
    parent.objects.link(e)
    return e


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    main = bpy.context.scene.collection
    bm = box(-2.6, 1.7, -1.7, 1.5, 0, 0.1)
    box(-1.05, 1.7, 0.4, 1.5, 0.1, 0.4, bm)
    box(0.4, 1.7, 0.4, 1.5, 0.4, 0.7, bm)
    obj_from(bm, "Terrace", DARK, (0, 0, LIFT))
    ground = bpy.data.materials.new("Ground")
    ground.diffuse_color = DARK
    bpy.data.objects["Terrace"].data.materials.append(ground)
    rec.space.shading.color_type = "MATERIAL"
    head, post = collection("Lamp head"), collection("Lamp post")
    shade = obj_from(lathe([(0.03, 0.0), (0.17, -0.12), (0.19, -0.12), (0.19, -0.1), (0.06, 0.02), (0.06, 0.08), (0.03, 0.08)],
                           32), "Shade", ORANGE)
    smooth(into(head, shade))
    parts = [obj_from(lathe([(0, 0), (0.2, 0), (0.2, 0.06), (0.05, 0.12), (0.05, 1.35), (0, 1.35)], 32), "Pole", STEEL),
             obj_from(lathe([(0.052, 0.5), (0.1, 0.5), (0.1, 0.62), (0.052, 0.62)], 32), "Collar", BODY),
             obj_from(box(-0.02, 0.42, -0.03, 0.03, 1.26, 1.32), "Arm", STEEL)]
    bpy.context.view_layer.update()
    for ob in parts:
        if ob.name != "Arm":
            smooth(ob)
        into(post, ob)
    instance("Head", head, post, (0.36, 0, 1.2))
    for i, (p, t, s) in enumerate(POSTS):
        instance(f"Post {i}", post, main, Vector(p) + Vector((0, 0, LIFT)), t, s)
    for c in (head, post):
        bpy.context.view_layer.layer_collection.children[c.name].exclude = True
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.space.show_region_header = True
    rec.look((-0.1, 0.1, 0.75), 7.6, 12, 26)


def local(p):
    """A point of the edited post -> world."""
    at, turn, scale = POSTS[EDITED]
    return Matrix.Translation(Vector(at) + Vector((0, 0, LIFT))) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ (Vector(p) * scale)


def press(rec, p, after=0.6):
    yield from rec.move((p[0] - rec.region.x, rec.area.height - rec.region.y + rec.area.y - p[1]), 0.8)
    yield from rec.wait(0.25)
    yield from rec.click(after=after)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.5, 0)))
    rec.step("Five lamps, one collection", "Each lamp is an instance, and its head is an instance inside it.")
    yield from rec.wait(1.3)
    rec.step("Edit it where it stands", "Select any lamp and press the collection icon in the header. Its original parts "
             "appear right there, the other lamps hide.", ["LMB"])
    yield from select(rec, local((0, -0.05, 0.3)))
    yield from press(rec, START, 1.2)
    rec.step("Change the post", "Move the collar up to the arm. New objects would join the collection too.", ["G", "Z"])
    yield from select(rec, local((0, -0.1, 0.56)))
    yield from rec.key("G", after=0.1)
    yield from rec.key("Z", after=0.1)
    x, y = rec.mouse
    yield from rec.move((x, rec.point(local((0, -0.1, 1.06)))[1]), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.5)
    rec.step("Go one level deeper", "Select the lamp head. Open Nested, the third icon, opens its own collection.", ["LMB"])
    yield from select(rec, local((0.36, -0.1, 1.15)))
    yield from press(rec, NESTED, 0.9)
    yield from rec.move(rec.point(local((0.7, -0.1, 1.15))), 0.7)
    yield from rec.key("S", after=0.1)
    c, m = Vector(rec.point(local((0.36, 0, 1.2)))), Vector(rec.mouse)
    yield from rec.move(tuple(c + (m - c) * 1.6), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.6)
    rec.step("Stop, and Stop again", "The red icon closes one level at a time. Every lamp has the new collar and the "
             "wide head.", ["LMB"])
    yield from press(rec, STOP, 0.8)
    yield from press(rec, STOP, 0.9)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(25, 2.0, 1.08)
    yield from rec.wait(0.8)
