import bpy
import bmesh
import addon_utils
import os
import json
from statistics import median, StatisticsError
from mathutils import Vector
from typing import Any, Iterable, Callable, Optional
from functools import wraps


############################## Progress Bar Utilities ##############################

def progress(i: int, total: int, prefix: str = ""):
    """Display a progress bar in the console.
    
    Args:
        i: Current iteration (1-indexed)
        total: Total number of items
        prefix: Optional prefix text before the progress bar
    """
    bar_len = 30
    filled = int(bar_len * (i / total))
    bar = "█" * filled + "·" * (bar_len - filled)
    print(f"\r{prefix} [{bar}] {i}/{total}", end="", flush=True)


def with_progress(items: Iterable, prefix: str = "Processing", total: Optional[int] = None):
    """Context manager that wraps an iterable with a progress bar.
    
    Usage:
        for item in with_progress(items, prefix="Processing items"):
            # process item
    
    Args:
        items: Iterable to process
        prefix: Text to display before the progress bar
        total: Total count (if None, will try to use len() on items)
    
    Yields:
        Items from the iterable, one at a time
    """
    items_list = list(items) if not isinstance(items, (list, tuple)) else items
    total_count = total if total is not None else len(items_list)
    
    if total_count > 0:
        print(f"{prefix} {total_count} item(s)...\n")
    
    for i, item in enumerate(items_list, 1):
        if total_count > 0:
            progress(i, total_count, prefix=prefix)
        yield item
    
    if total_count > 0:
        print("\nDone ✔")


def progress_decorator(prefix: str = "Processing", get_items: Optional[Callable] = None):
    """Decorator to add progress bar to functions that process iterables.
    
    Usage:
        @progress_decorator(prefix="Adding modifiers")
        def process_objects(self, objects):
            for obj in objects:
                # process obj
    
    Or with custom item getter:
        @progress_decorator(prefix="Processing", get_items=lambda self, *args: args[0])
        def my_function(self, items):
            for item in items:
                # process item
    
    Args:
        prefix: Text to display before the progress bar
        get_items: Optional function to extract the iterable from function arguments.
                   If None, assumes the first argument is the iterable.
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Get the iterable
            if get_items:
                items = get_items(*args, **kwargs)
            else:
                # Try to find an iterable in args or kwargs
                items = None
                for arg in args:
                    if isinstance(arg, (list, tuple)) or hasattr(arg, '__iter__'):
                        items = arg
                        break
                if items is None:
                    for value in kwargs.values():
                        if isinstance(value, (list, tuple)) or hasattr(value, '__iter__'):
                            items = value
                            break
            
            if items is None:
                # No iterable found, just call the function normally
                return func(*args, **kwargs)
            
            # Wrap the iterable with progress
            items_list = list(items) if not isinstance(items, (list, tuple)) else items
            total = len(items_list)
            
            if total > 0:
                print(f"{prefix} {total} item(s)...\n")
            
            # Create a generator that yields items and updates progress
            def progress_items():
                for i, item in enumerate(items_list, 1):
                    if total > 0:
                        progress(i, total, prefix=prefix)
                    yield item
                if total > 0:
                    print("\nDone ✔")
            
            # Replace the iterable argument with the progress-wrapped version
            new_args = list(args)
            for i, arg in enumerate(new_args):
                if arg is items:
                    new_args[i] = progress_items()
                    break
            
            if items not in new_args:
                # Items might be in kwargs
                for key, value in kwargs.items():
                    if value is items:
                        kwargs[key] = progress_items()
                        break
            
            return func(*new_args, **kwargs)
        return wrapper
    return decorator


############################## Context Override ##############################

def ContextOverride(area):
    for window in bpy.context.window_manager.windows:
        screen = window.screen
        for screen_area in screen.areas:
            if screen_area.ui_type == area.ui_type:
                for region in screen_area.regions:
                    if region.type == "WINDOW":
                        context_override = {
                            "window": window,
                            "screen": screen,
                            "area": screen_area,
                            "region": region,
                            "scene": bpy.context.scene,
                            "edit_object": bpy.context.edit_object,
                            "active_object": bpy.context.active_object,
                            "selected_objects": bpy.context.selected_objects,
                        }
                        return context_override
    raise Exception("ERROR: Override failed!")

def get_object_col_names(object):
    found_cols = []
    for col in bpy.data.collections:
        if object.name in col.objects:
            found_cols.append(col.name)
    return '_'.join(found_cols) 

def view_selected_uv():
    active = bpy.context.view_layer.objects.active
    selected_verts = []
    selected_faces = set()

    view_3d = [area for area in bpy.context.screen.areas if area.type == "VIEW_3D"]
    view_3d = view_3d[0]

    if not bpy.context.tool_settings.use_uv_select_sync:
        try:
            mesh = bpy.context.active_object.data
            bm = bmesh.from_edit_mesh(mesh)

            uvl = bm.loops.layers.uv[mesh.uv_layers.active_index]

            for face in bm.faces:
                if not face.select:
                    continue
                for loop in face.loops:
                    # Blender 5.0+ compatibility
                    if hasattr(loop, "uv_select_vert"):
                        if not loop.uv_select_vert:
                            continue
                    elif not loop[uvl].select:
                        continue
                    selected_verts.append(loop.vert)
                    selected_faces.add(face)

            med_x = median([x.co[0] for x in selected_verts])
            med_y = median([y.co[1] for y in selected_verts])
            med_z = median([z.co[2] for z in selected_verts])

            # Put cursor to selected verts median
            bpy.context.scene.cursor.location = active.matrix_world @ Vector(
                (med_x, med_y, med_z)
            )

            bpy.ops.mesh.hide(unselected=True)
            bpy.ops.mesh.select_all(action="DESELECT")
            bpy.ops.uv.select_all(action="DESELECT")

            for v in selected_verts:
                v.select = True
            for f in selected_faces:
                f.select = True

            bm.select_flush(True)
            bmesh.update_edit_mesh(mesh)

            context_override = ContextOverride(view_3d)
            with bpy.context.temp_override(**context_override):
                bpy.ops.view3d.view_selected()

            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.reveal(select=False)

        except StatisticsError:
            print("Empty selection!")
    else:
        context_override = ContextOverride(view_3d)
        with bpy.context.temp_override(**context_override):
            bpy.ops.view3d.view_selected()


def get_iop(dictionary, query):
    debug = bpy.context.preferences.addons["InteractionOps"].preferences.IOPS_DEBUG
    if debug:
        print("Query from Blender:", query)
    current = dictionary
    for key in query:
        next_ = current.get(key)
        if next_ is None:
            continue
        current = next_
        if not isinstance(current, dict):
            return current
    return lambda: print("No entry in the dictionary for ", [q for q in query])


def get_addon(addon, debug=False):

    # look for addon by name and find folder name and path
    # Note, this will also find addons that aren't registered!

    for mod in addon_utils.modules():
        name = mod.bl_info["name"]
        version = mod.bl_info.get("version", None)
        foldername = mod.__name__
        path = mod.__file__
        enabled = addon_utils.check(foldername)[1]

        if name == addon:
            return enabled, foldername, version, path

    return False, None, None, None


def no_operator():
    print("Operator not defined!")


def uv_select_mode(mode):
    # In Blender 5.0+, "ISLAND" is no longer a valid enum value
    # Instead, use_uv_select_island is a separate boolean toggle
    if mode == "ISLAND":
        uv_island_toggle()
    else:
        bpy.context.tool_settings.uv_select_mode = mode


def uv_island_toggle():
    """Toggle UV island selection mode (Blender 5.0+ compatible)"""
    bpy.context.scene.tool_settings.use_uv_select_island = not bpy.context.scene.tool_settings.use_uv_select_island


def uv_sync_toggle():
    flag = bpy.context.tool_settings.use_uv_select_sync
    bpy.context.tool_settings.use_uv_select_sync = not flag
    print("UV Sync:", flag)


def uv_visual_cursor():
    """F4 in the UV editor: visual 2D-cursor placement. Mirrors the 3D-view
    F4 = visual origin (`cursor_origin_mesh`) so the key is consistent across
    both editors. The modal op guards context itself; we only gate on having
    a mesh in edit mode."""
    obj = bpy.context.active_object
    if obj is not None and obj.type == "MESH" and obj.mode == "EDIT":
        bpy.ops.iops.uv_visual_cursor("INVOKE_DEFAULT")
    else:
        print("VisualCursorUV: requires a mesh in edit mode")


def uv_snap_cursor_selected():
    """ESC in the UV editor: 2D cursor to selected. The dictionary lookup for
    the image editor ignores the object mode, so this also gets called in
    object mode, with no UV map or on a render result, where the operator's
    poll fails; do nothing there."""
    if bpy.ops.uv.snap_cursor.poll():
        bpy.ops.uv.snap_cursor(target="SELECTED")
    else:
        print("UV snap cursor: requires a mesh with UVs in edit mode")


def mesh_select_mode(type):
    if bpy.context.mode == "OBJECT":
        object_mode_switch("EDIT")
    bpy.ops.mesh.select_mode(type=type)

def mesh_selection_convert(type):
    print("Mesh selection convert:", type)
    match type:
        case "VERT":
            bpy.ops.iops.mesh_to_verts()
        case "EDGE":
            bpy.ops.iops.mesh_to_edges()
        case "FACE":
            bpy.ops.iops.mesh_to_faces()


def mesh_object_shade_smooth():
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "MESH" or ob.mode != "OBJECT":
        return
    bpy.ops.object.shade_smooth()


def mesh_edit_select_more():
    if bpy.context.mode != "EDIT_MESH":
        return
    bpy.ops.mesh.select_more()


def object_mode_switch(mode):
    bpy.ops.object.mode_set(mode=mode)


def curve_family_toggle_cyclic():
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type not in {"CURVE", "CURVES"}:
        return
    prev = ob.mode
    if prev != "EDIT":
        bpy.ops.object.mode_set(mode="EDIT")
    if ob.type == "CURVE":
        bpy.ops.curve.cyclic_toggle()
    else:
        bpy.ops.curves.cyclic_toggle()
    if prev != "EDIT":
        bpy.ops.object.mode_set(mode=prev)


def curve_object_switch_direction():
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "CURVE":
        return
    prev = ob.mode
    if prev != "EDIT":
        bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.curve.switch_direction()
    if prev != "EDIT":
        bpy.ops.object.mode_set(mode=prev)


def curve_family_select_more():
    ob = bpy.context.object
    if not ob:
        return
    if ob.type == "CURVE":
        bpy.ops.curve.select_more()
    elif ob.type == "CURVES":
        bpy.ops.curves.select_more()


def font_object_convert_to_curve():
    bpy.ops.object.convert(target="CURVE")


def font_edit_toggle_bold():
    if bpy.context.object and bpy.context.object.type == "FONT":
        try:
            bpy.ops.font.style_toggle(style="BOLD")
        except RuntimeError:
            pass


def lattice_flip_u():
    if bpy.context.object and bpy.context.object.type == "LATTICE":
        bpy.ops.lattice.flip(axis="U")


def meta_bump_resolution(step=0.1):
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "META" or not ob.data:
        return
    d = ob.data
    if "resolution" in d.bl_rna.properties:
        r = d.resolution
        d.resolution = float(min(1.0, max(0.05, r + step)))


def meta_bump_threshold(delta=0.05):
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "META" or not ob.data:
        return
    d = ob.data
    if "threshold" in d.bl_rna.properties:
        d.threshold = float(max(0.001, min(5.0, d.threshold + delta)))


def light_toggle_shadow():
    ob = bpy.context.view_layer.objects.active
    if ob and ob.type == "LIGHT" and ob.data and "use_shadow" in ob.data.bl_rna.properties:
        ob.data.use_shadow = not ob.data.use_shadow


def light_boost_energy():
    ob = bpy.context.view_layer.objects.active
    if ob and ob.type == "LIGHT" and ob.data and "energy" in ob.data.bl_rna.properties:
        ob.data.energy = min(float(ob.data.energy) * 1.5, 1e7)


def light_cycle_type():
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "LIGHT" or not ob.data:
        return
    order = ("POINT", "SUN", "SPOT", "AREA")
    try:
        i = order.index(ob.data.type)
        ob.data.type = order[(i + 1) % len(order)]
    except ValueError:
        ob.data.type = "POINT"


def light_toggle_specular():
    ob = bpy.context.view_layer.objects.active
    if ob and ob.type == "LIGHT" and ob.data and "specular_factor" in ob.data.bl_rna.properties:
        f = ob.data.specular_factor
        ob.data.specular_factor = 0.0 if f > 0.01 else 1.0
    elif ob and ob.type == "LIGHT" and ob.data and "use_specular" in ob.data.bl_rna.properties:
        ob.data.use_specular = not ob.data.use_specular


def camera_toggle_depth_of_field():
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "CAMERA" or not ob.data:
        return
    dof = ob.data.dof
    if dof and "use_dof" in dof.bl_rna.properties:
        dof.use_dof = not dof.use_dof


def camera_nudge_lens(delta=5.0):
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "CAMERA" or not ob.data:
        return
    if ob.data.type == "PERSP" and "lens" in ob.data.bl_rna.properties:
        ob.data.lens = float(min(5000.0, max(1.0, ob.data.lens + delta)))


def _view3d_context_override():
    """VIEW_3D window region for temp_override (IOPS invoke often has wrong region)."""
    ctx = bpy.context
    if ctx.window:
        screen = ctx.window.screen
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            for region in area.regions:
                if region.type == "WINDOW":
                    return {
                        "window": ctx.window,
                        "screen": screen,
                        "area": area,
                        "region": region,
                    }
    for window in ctx.window_manager.windows:
        screen = window.screen
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            for region in area.regions:
                if region.type == "WINDOW":
                    return {
                        "window": window,
                        "screen": screen,
                        "area": area,
                        "region": region,
                    }
    return None


def _run_view3d_op(op_attr):
    ovr = _view3d_context_override()
    if not ovr:
        return
    op = getattr(bpy.ops.view3d, op_attr, None)
    if op is None:
        return
    with bpy.context.temp_override(**ovr):
        try:
            op()
        except RuntimeError:
            pass


def camera_object_as_camera():
    _run_view3d_op("object_as_camera")


def camera_view_through():
    _run_view3d_op("view_camera")


def camera_align_to_view():
    _run_view3d_op("camera_to_view")


def probe_boost_influence(factor=1.25):
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "LIGHT_PROBE" or not ob.data:
        return
    d = ob.data
    if "influence_distance" in d.bl_rna.properties:
        dist = float(d.influence_distance)
        d.influence_distance = dist * factor if dist > 0 else 1.0


def probe_shrink_influence(factor=0.8):
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "LIGHT_PROBE" or not ob.data:
        return
    d = ob.data
    if "influence_distance" in d.bl_rna.properties:
        d.influence_distance = max(0.01, float(d.influence_distance) * factor)


def probe_toggle_clip():
    ob = bpy.context.view_layer.objects.active
    if not ob or ob.type != "LIGHT_PROBE" or not ob.data:
        return
    d = ob.data
    if "use_custom_parallax" in d.bl_rna.properties:
        d.use_custom_parallax = not d.use_custom_parallax
    elif "show_clip" in d.bl_rna.properties:
        d.show_clip = not d.show_clip


def probe_toggle_viewport_hide():
    ob = bpy.context.view_layer.objects.active
    if ob and ob.type == "LIGHT_PROBE":
        ob.hide_viewport = not ob.hide_viewport


def align_to_face():
    bpy.ops.iops.mesh_align_object_to_face("INVOKE_DEFAULT")


def curve_subdivide():
    bpy.ops.iops.curve_subdivide("INVOKE_DEFAULT")


def curve_spline_type():
    bpy.ops.iops.curve_spline_type("INVOKE_DEFAULT")


def cursor_origin_mesh():
    if bpy.context.view_layer.objects.selected[
        :
    ] != [] and bpy.context.view_layer.objects.active.type in {"MESH", "LIGHT"}:
        bpy.ops.iops.cursor_origin_mesh("INVOKE_DEFAULT")
    else:
        print("VisualOrigin: Selection is empty!")


def cursor_origin_selected():
    bpy.ops.view3d.snap_cursor_to_selected()
    bpy.ops.object.editmode_toggle()
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")


def empty_to_cursor():
    scene = bpy.context.scene
    objs = bpy.context.selected_objects
    if len(objs) > 0:
        for ob in objs:
            if ob.type == "EMPTY":
                ob.location = scene.cursor.location
                ob.rotation_euler = scene.cursor.rotation_euler


def match_dimensions():
    selection = bpy.context.view_layer.objects.selected
    active = bpy.context.view_layer.objects.active

    if len(selection) > 0:
        for ob in selection:
            ob.dimensions = active.dimensions


def set_display_mode(mode):
    bpy.context.area.spaces.active.display_mode = mode


############################## ZALOOPOK ##############################
def z_connect():
    mesh = bpy.context.view_layer.objects.active.data
    bm = bmesh.from_edit_mesh(mesh)
    sel = set([a for a in bm.edges if a.select])
    es = set()
    for e in sel:
        e.select = False
        fs = set()
        for lf in e.link_faces:
            if len(set(lf.edges[:]).intersection(sel)) > 1:
                fs.add(lf)
        if fs:
            es.add(e)
    r1 = bmesh.ops.bisect_edges(bm, edges=list(es), cuts=1)["geom_split"]
    vs = [a for a in r1 if type(a) is bmesh.types.BMVert]
    r2 = bmesh.ops.connect_verts(bm, verts=vs, check_degenerate=True)["edges"]
    for e in r2:
        e.select = True
    bmesh.update_edit_mesh(mesh)


# WarningMessage
def ShowMessageBox(text="", title="WARNING", icon="ERROR"):
    def draw(self, context):
        self.layout.label(text=text)

    bpy.context.window_manager.popup_menu(draw, title=title, icon=icon)


def get_active_and_selected():
    active = bpy.context.view_layer.objects.active
    objects = []
    for ob in bpy.context.view_layer.objects.selected:
        if ob is not active:
            objects.append(ob)
    return active, objects


############################## Keymaps ##############################
old_new_km_map = {
    "iops.call_data_panel": "iops.call_panel_data",
    "iops.call_tm_panel": "iops.call_panel_tm",
    "iops.call_tps_panel": "iops.call_panel_tps",
    "iops.line_up_edges": "iops.z_line_up_edges",
    "iops.eq_edges": "iops.z_eq_edges",
    "iops.drag_snap": "iops.object_drag_snap",
    "iops.drag_snap_uv": "iops.uv_drag_snap_uv",
    "iops.drag_snap_cursor": "iops.object_drag_snap_cursor",
    "iops.f1": "iops.function_f1",
    "iops.f2": "iops.function_f2",
    "iops.f3": "iops.function_f3",
    "iops.f4": "iops.function_f4",
    "iops.f5": "iops.function_f5",
    "iops.esc": "iops.function_esc",
    "iops.to_verts": "iops.mesh_to_verts",
    "iops.to_edges": "iops.mesh_to_edges",
    "iops.to_faces": "iops.mesh_to_faces",
    "iops.align_origin_to_normal": "iops.mesh_align_origin_to_normal",
    "iops.mouseover_fill_select": "iops.mesh_mouseover_fill_select",
    "iops.run_text": "iops.scripts_run_text",
    "iops.call_mt_executor": "iops.scripts_call_mt_executor",
    "iops.to_grid_from_active": "iops.object_to_grid_from_active",
    "iops.modal_three_point_rotation": "iops.object_modal_three_point_rotation",
    "iops.active_object_scroll_up": "iops.object_active_object_scroll_up",
    "iops.active_object_scroll_down": "iops.object_active_object_scroll_down",
    "iops.straight_bevel": "iops.mesh_straight_bevel",
    "iops.edge_shear": "iops.mesh_shear",
    "iops.mesh_face_shear": "iops.mesh_shear",
}

km_to_remove = ['iops.snap_scroll_down',
             'iops.snap_scroll_up',
             'iops.ppoint_scroll_down',
             'iops.ppoint_scroll_up',
             'iops.axis_scroll_down',
             'iops.axis_scroll_up',
             'iops.prop_scroll_down',
             'iops.prop_scroll_up',
             'iops.object_drag_snap_uv',]


def keymap_name_for_idname(idname):
    """Return the addon keymap an iops operator should live in, based on its
    idname prefix. Single source of truth shared by `register_keymaps` and the
    new-operator scan so routing can never drift between the two."""
    if "iops.library" in idname:
        return "3D View"
    if ".z_" in idname or "iops.mesh" in idname:
        return "Mesh"
    # RMB-driven cursor placement must live in the 3D View region keymap,
    # not in Window (which would swallow right-clicks in every editor).
    if idname.startswith("iops.cursor_place"):
        return "3D View"
    # Ctrl+` is Blender's own gizmo toggle in the 3D View region keymap,
    # which is handled before Window; the External pie has to sit in the
    # same keymap to take the key.
    if idname == "iops.call_pie_external":
        return "3D View"
    if "iops.object" in idname:
        return "Object Mode"
    if "iops.uv" in idname:
        return "UV Editor"
    # The exact-match clause is load-bearing, not a duplicate: "call_pie_"
    # breaks the "iops.node" substring test, so iops.call_pie_node would
    # otherwise fall through to "Window" and silently lose its keymap.
    if "iops.node" in idname or idname == "iops.call_pie_node":
        return "Node Editor"
    return "Window"


# Operators that also work in another editor: their binding is mirrored into
# that editor's keymap at registration (Visual UV runs in the UV Editor too,
# whose main region never reads the "Mesh" keymap). The mirror is derived from
# the primary binding and never saved or listed on its own, so the primary
# keymap stays the one place the binding lives.
MIRROR_KEYMAPS = {"iops.mesh_visual_uv": ("UV Editor",)}


def is_keymap_mirror(keymap_name, idname):
    """True for a mirrored keymap item (see MIRROR_KEYMAPS)."""
    return keymap_name in MIRROR_KEYMAPS.get(idname, ())


def register_keymaps(keys):
    kc = bpy.context.window_manager.keyconfigs.addon
    km_cache = {}

    km_space_types = {"3D View": "VIEW_3D", "Node Editor": "NODE_EDITOR"}

    def items_for(name):
        if name not in km_cache:
            km_cache[name] = kc.keymaps.new(
                name,
                space_type=km_space_types.get(name, "EMPTY"),
            ).keymap_items
        return km_cache[name]

    # Pre-create the keymaps so they exist even when `keys` is empty
    # (the prefs Keymaps UI reads these by name).
    for name in ("Window", "Mesh", "Object Mode", "UV Editor", "3D View",
                 "Node Editor"):
        items_for(name)

    for k in keys:
        for name in (keymap_name_for_idname(k[0]),) + MIRROR_KEYMAPS.get(k[0], ()):
            items_for(name).new(
                k[0], k[1], k[2], ctrl=k[3], alt=k[4], shift=k[5], oskey=k[6]
            )
    print("IOPS Keymaps registered")


def build_bindable_defaults():
    """Return keymap tuples for every bindable IOPS operator.

    The bindable set is the union of two sources:
      1. `keys_default` — the shipped default-binding table (also the home of
         the dynamically-registered ops, e.g. the pie/panel callers, that have
         no stampable Python class).
      2. Every registered `IOPS_OT_*` operator class whose `is_bindable` class
         attribute is True — the per-operator opt-in. Operators flagged this
         way but absent from `keys_default` register unbound (type NONE) for
         the user to assign.

    To make a new operator bindable: set `is_bindable = True` on its class
    (it appears unbound in the prefs Keymaps "Other" bucket), and optionally
    add a `keys_default` line if you want to ship a default key."""
    from ..prefs.hotkeys_default import keys_default
    out = {k[0]: list(k) for k in keys_default}
    for name in dir(bpy.types):
        if not name.startswith("IOPS_OT_"):
            continue
        cls = getattr(bpy.types, name)
        if getattr(cls, "is_bindable", False):
            idname = getattr(cls, "bl_idname", None)
            if idname and idname not in out:
                out[idname] = [idname, "NONE", "PRESS",
                               False, False, False, False]
    return list(out.values())


def merge_missing_defaults(keys):
    """Append any bindable-operator default whose idname isn't already present
    in `keys`. Append-only and idempotent — never overrides a user binding.

    Called on load so operators newly made bindable (added to `keys_default`
    or flagged `is_bindable`) become available even for users who already have
    a saved `iops_hotkeys_user.py` file. Works in-memory only; the file is
    rewritten solely when the user clicks Save.

    Rows saved under a renamed operator's old idname first move to the new
    idname (`migrate_key_rows`), keeping the user's binding."""
    from .renamed_idnames import migrate_key_rows
    keys = migrate_key_rows(keys)
    existing = {k[0] for k in keys}
    merged = list(keys)
    for dk in build_bindable_defaults():
        if dk[0] not in existing:
            merged.append(list(dk))
    return merged


# UI toggle keymaps — kept separate from `keys_default` so the user-hotkey
# save/load flow can't drop them. These bind marker operators (do nothing
# when fired directly); the modal operators that draw HUD/Help look up the
# kmi by idname and compare `event.type` to `kmi.type`.
ui_toggle_keys_default = [
    ("iops.ui_help_toggle",        "H",     "PRESS", False, False, False, False),
    ("iops.ui_hud_params_toggle",  "SLASH", "PRESS", False, False, False, False),
]


def register_ui_toggle_keymaps():
    km = bpy.context.window_manager.keyconfigs.addon.keymaps.new("Window")
    items = km.keymap_items
    existing = {it.idname for it in items}
    for idname, key, value, ctrl, alt, shift, oskey in ui_toggle_keys_default:
        if idname in existing:
            continue
        items.new(idname, key, value, ctrl=ctrl, alt=alt, shift=shift,
                  oskey=oskey)
    print("IOPS UI-toggle keymaps registered")


def get_ui_toggle_key(idname: str, default: str) -> str:
    """Return the event-type currently bound to a UI-toggle marker
    operator, or `default` if the kmi can't be found. Reads the *user*
    keyconfig so user rebindings are honored."""
    try:
        kc = bpy.context.window_manager.keyconfigs.user
    except AttributeError:
        return default
    if kc is None:
        return default
    for km in kc.keymaps:
        for kmi in km.keymap_items:
            if kmi.idname == idname:
                return kmi.type
    return default


def unregister_keymaps():
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc is None:
        return
    for keymap in kc.keymaps:
        if not keymap:
            continue
        keymapItems = keymap.keymap_items
        toDelete = tuple(
            item for item in keymapItems if item.idname.startswith("iops.")
        )
        for item in toDelete:
            keymapItems.remove(item)
    print("IOPS Keymaps unregistered")

def fix_old_keymaps():
    path = bpy.utils.script_path_user()
    user_hotkeys_file = os.path.join(
        path, "presets", "IOPS", "iops_hotkeys_user.py"
    )
    fixed_km = []

    if os.path.exists(user_hotkeys_file):
        try:
            with open(user_hotkeys_file, 'r', encoding='utf-8') as f:
                keys_user_old = json.load(f)
            
            if not isinstance(keys_user_old, list):
                print("IOPS: Invalid hotkeys file format in fix_old_keymaps")
                return
            
            changed = False
            for km in keys_user_old:
                if not isinstance(km, list) or len(km) < 1:
                    changed = True
                    continue
                if km[0] not in km_to_remove:
                    if km[0] in old_new_km_map.keys():
                        km[0] = old_new_km_map[km[0]]
                        changed = True
                    fixed_km.append(km)
                else:
                    changed = True

            # Runs at every addon register, in every open Blender — leave
            # the user's file untouched unless there was something to fix.
            if not changed:
                return

            # Write with atomic operation
            temp_file = user_hotkeys_file + ".tmp"
            with open(temp_file, "w", encoding='utf-8') as f:
                f.write("[" + ",\n".join(json.dumps(i) for i in fixed_km) + "]\n")
            
            os.replace(temp_file, user_hotkeys_file)
            
        except (json.JSONDecodeError, IOError, UnicodeDecodeError, Exception) as e:
            print(f"IOPS: Error fixing old keymaps - {e}")
            # Clean up temp file if it exists
            temp_file = user_hotkeys_file + ".tmp"
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except Exception:
                    pass
