"""Per-material menu of the Materials panel list and the viewport shelf.

Both UIs fire iops.material_menu with the material's key; it stores the
target (state.set_menu_target) and opens IOPS_MT_material_item
(ui/iops_materials_panel.py). Every menu item gets the material's key as
operator properties, so the operators below never depend on the stored
target once they run (redo works on the same material).
"""
import bpy

from ...utils import materials_core as core
from . import common, remap, slots, state


class _MaterialProps:
    material: bpy.props.StringProperty(options={"SKIP_SAVE", "HIDDEN"})
    library: bpy.props.StringProperty(options={"SKIP_SAVE", "HIDDEN"})

    def find(self):
        return common.find_material(self.material, self.library)


def _changed(context):
    state.invalidate_sources()
    common.tag_redraw(context)


def has_duplicate_family(mat):
    """True when `mat` is local and another local material shares its base
    name (`Steel` / `Steel.001`): Merge Duplicates has something to do."""
    if mat is None or mat.library is not None:
        return False
    base = core.base_name(mat.name)
    count = 0
    for other in bpy.data.materials:
        if other.library is None and core.base_name(other.name) == base:
            count += 1
            if count > 1:
                return True
    return False


class IOPS_OT_MaterialMenu(_MaterialProps, bpy.types.Operator):
    """Functions of this material"""

    bl_idname = "iops.material_menu"
    bl_label = "Material Menu"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        mat = self.find()
        if mat is None:
            self.report({"WARNING"}, f"Material {self.material} not found")
            return {"CANCELLED"}
        state.set_menu_target(mat)
        bpy.ops.wm.call_menu(name="IOPS_MT_material_item")
        return {"FINISHED"}


class IOPS_OT_MaterialRename(_MaterialProps, bpy.types.Operator):
    """Rename this material"""

    bl_idname = "iops.material_rename"
    bl_label = "Rename Material"
    bl_options = {"REGISTER", "UNDO"}

    new_name: bpy.props.StringProperty(name="Name")

    def invoke(self, context, event):
        mat = self.find()
        if mat is None or common.is_linked(mat):
            self.report({"INFO"}, "A linked material cannot be renamed")
            return {"CANCELLED"}
        self.new_name = mat.name
        return context.window_manager.invoke_props_dialog(
            self, confirm_text="Rename")

    def draw(self, context):
        row = self.layout.row()
        row.activate_init = True
        row.prop(self, "new_name", text="")

    def execute(self, context):
        mat = self.find()
        if mat is None or common.is_linked(mat):
            self.report({"INFO"}, "A linked material cannot be renamed")
            return {"CANCELLED"}
        name = self.new_name.strip()
        if not name:
            self.report({"INFO"}, "The name is empty")
            return {"CANCELLED"}
        was_active = state.active_material(context) == mat
        old = mat.name
        mat.name = name
        # self.material keeps the old name: redo starts from the undone
        # state, where the material still has it
        if was_active:
            state.set_active(mat, context)
        state.set_menu_target(mat)
        _changed(context)
        if mat.name != name:
            self.report({"INFO"}, f"Renamed {old} to {mat.name} "
                                  f"({name} is taken)")
        else:
            self.report({"INFO"}, f"Renamed {old} to {mat.name}")
        return {"FINISHED"}


class IOPS_OT_MaterialDelete(_MaterialProps, bpy.types.Operator):
    """Delete this material; slots that held it become empty"""

    bl_idname = "iops.material_delete"
    bl_label = "Delete Material"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        mat = self.find()
        if mat is None or common.is_linked(mat):
            self.report({"INFO"}, "A linked material cannot be deleted")
            return {"CANCELLED"}
        users = common.real_users(mat)
        if users <= 0:
            return self.execute(context)
        return context.window_manager.invoke_confirm(
            self, event, title=f"Delete {mat.name}?",
            message=f"It has {core.plural(users, 'user')}; the slots that "
                    f"hold it become empty.",
            confirm_text="Delete", icon="WARNING")

    def execute(self, context):
        mat = self.find()
        if mat is None or common.is_linked(mat):
            self.report({"INFO"}, "A linked material cannot be deleted")
            return {"CANCELLED"}
        name = mat.name
        bpy.data.materials.remove(mat)
        _changed(context)
        self.report({"INFO"}, f"Deleted {name}")
        return {"FINISHED"}


class IOPS_OT_MaterialDuplicate(_MaterialProps, bpy.types.Operator):
    """Make a local copy of this material (named "<name> Copy", never with a
    numbered suffix that would stack it as a duplicate) and make it the
    active material"""

    bl_idname = "iops.material_duplicate"
    bl_label = "Duplicate Material"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        mat = self.find()
        if mat is None:
            self.report({"WARNING"}, f"Material {self.material} not found")
            return {"CANCELLED"}
        taken = [m.name for m in bpy.data.materials if m.library is None]
        new = mat.copy()
        new.name = core.next_material_name(taken, f"{mat.name} Copy")
        # a copy is not a second asset of the same thing
        if new.asset_data is not None:
            new.asset_clear()
        new.use_fake_user = False
        state.set_active(new, context)
        _changed(context)
        self.report({"INFO"}, f"Duplicated {mat.name} as {new.name}")
        return {"FINISHED"}


def _replace_items(self, context):
    """Every material except the source, for the search popup. The list is
    kept on the module: Blender needs the strings alive while it shows."""
    items, keys = [], {}
    for i, mat in enumerate(bpy.data.materials):
        key = common.material_key(mat)
        if key == (self.material, self.library):
            continue
        ident = str(i)
        keys[ident] = key
        if mat.library is None:
            items.append((ident, mat.name, "", "MATERIAL", len(items)))
        else:
            lib = bpy.path.basename(mat.library.filepath)
            items.append((ident, f"{mat.name} ({lib})",
                          f"Linked from {mat.library.filepath}", "LINKED",
                          len(items)))
    if not items:
        items.append(("NONE", "No other material", "", "INFO", 0))
    _REPLACE_ITEMS["items"], _REPLACE_ITEMS["keys"] = items, keys
    return items


_REPLACE_ITEMS = {"items": [], "keys": {}}


def replace_material(source, target, collapse_slots=True, remove_empty=False):
    """Every user of `source` takes `target` instead. A local source is
    remapped file-wide (remap.remap_file); a linked one only in the slots
    of local objects. Returns (objects changed, {skip label: count},
    slots collapsed or None, empty slots removed or None)."""
    mapping = {source: target}
    skipped = {}
    if source.library is None:
        using = {}
        for obj in bpy.data.objects:
            if obj.data is not None and any(
                    s.material == source for s in
                    getattr(obj, "material_slots", ())):
                using[obj.data.as_pointer()] = obj.data
        objects = sum(1 for obj in bpy.data.objects
                      if obj.data is not None
                      and obj.data.as_pointer() in using)
        remap.remap_file(mapping)
        touched = list(using.values())
    else:
        good, skipped = common.split_compatible(
            [o for o in bpy.data.objects
             if any(s.material == source for s in
                    getattr(o, "material_slots", ()))])
        objects, touched = remap.remap_in_objects(good, mapping)
    repeats = empties = None
    if collapse_slots or remove_empty:
        r, e, slot_skipped = slots.cleanup_many(touched, collapse_slots,
                                                remove_empty)
        repeats = r if collapse_slots else None
        empties = e if remove_empty else None
        for label, n in slot_skipped.items():
            skipped[label] = skipped.get(label, 0) + n
    return objects, skipped, repeats, empties


class IOPS_OT_MaterialReplaceWith(_MaterialProps, bpy.types.Operator):
    """Replace this material with another one everywhere it is used"""

    bl_idname = "iops.material_replace_with"
    bl_label = "Replace Material With"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "target"

    target: bpy.props.EnumProperty(name="Replace With", items=_replace_items)
    collapse_slots: bpy.props.BoolProperty(
        name="Collapse Duplicate Slots", description="Afterwards, slots "
        "holding the same material collapse into the first one",
        default=True)
    remove_empty: bpy.props.BoolProperty(
        name="Remove Empty Slots", description="Afterwards, remove every "
        "empty slot; its faces move to the first remaining slot",
        default=False)

    def invoke(self, context, event):
        if self.find() is None:
            self.report({"WARNING"}, f"Material {self.material} not found")
            return {"CANCELLED"}
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        source = self.find()
        if source is None:
            self.report({"WARNING"}, f"Material {self.material} not found")
            return {"CANCELLED"}
        if not _REPLACE_ITEMS["keys"]:
            _replace_items(self, context)
        key = _REPLACE_ITEMS["keys"].get(self.target)
        target = common.find_material(*key) if key else None
        if target is None or target == source:
            self.report({"INFO"}, "No material picked to replace with")
            return {"CANCELLED"}
        objects, skipped, repeats, empties = replace_material(
            source, target, self.collapse_slots, self.remove_empty)
        _changed(context)
        text = (f"Replaced {source.name} with {target.name} on "
                f"{core.plural(objects, 'object')}")
        tail = core.format_merge_report(None, 0, repeats, empties)
        if tail != "Nothing to do":
            text += ", " + tail[0].lower() + tail[1:]
        more = core.format_skipped(skipped)
        self.report({"INFO"}, f"{text}, {more}" if more else text)
        return {"FINISHED"}


class IOPS_OT_MaterialFakeUser(_MaterialProps, bpy.types.Operator):
    """Switch the fake user of this material: with it on, the material is
    saved with the file even when nothing uses it"""

    bl_idname = "iops.material_fake_user"
    bl_label = "Fake User"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        mat = self.find()
        if mat is None or common.is_linked(mat):
            self.report({"INFO"}, "A linked material keeps its fake user")
            return {"CANCELLED"}
        mat.use_fake_user = not mat.use_fake_user
        _changed(context)
        state_text = "on" if mat.use_fake_user else "off"
        self.report({"INFO"}, f"Fake user of {mat.name} {state_text}")
        return {"FINISHED"}


def _shader_area(screen):
    for area in screen.areas:
        if area.type == "NODE_EDITOR" and area.ui_type == "ShaderNodeTree":
            return area
    return None


class IOPS_OT_MaterialOpenInShaderEditor(_MaterialProps, bpy.types.Operator):
    """Show this material in a Shader Editor: the one that is open, or a new
    one split off the 3D View (iops.split_screen_area)"""

    bl_idname = "iops.material_open_in_shader_editor"
    bl_label = "Open in Shader Editor"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        mat = self.find()
        if mat is None or mat.node_tree is None:
            self.report({"INFO"}, "The material has no node tree")
            return {"CANCELLED"}
        screen = context.screen
        area = _shader_area(screen)
        if area is None:
            if context.area is None or context.area.type != "VIEW_3D":
                self.report({"INFO"}, "Run it from the 3D View")
                return {"CANCELLED"}
            bpy.ops.iops.split_screen_area(
                area_type="NODE_EDITOR", ui="ShaderNodeTree", pos="BOTTOM",
                factor=0.4)
            area = _shader_area(screen)
            if area is None:
                self.report({"WARNING"}, "Could not open a Shader Editor")
                return {"CANCELLED"}
        space = area.spaces.active
        # the editor follows the active object when it holds the material;
        # otherwise it is pinned to the material's node tree
        obj = context.view_layer.objects.active
        index = -1
        if obj is not None and not space.pin:
            for i, slot in enumerate(getattr(obj, "material_slots", ())):
                if slot.material == mat:
                    index = i
                    break
        if index >= 0:
            obj.active_material_index = index
            space.pin = False
        else:
            space.node_tree = mat.node_tree
            space.pin = True
        area.tag_redraw()
        return {"FINISHED"}


class IOPS_OT_MaterialsRegeneratePreviews(_MaterialProps, bpy.types.Operator):
    """Render the material previews (thumbnails) again: of this material, or
    of every material when none is given"""

    bl_idname = "iops.materials_regenerate_previews"
    bl_label = "Regenerate Thumbnails"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        from ...ui.materials_shelf import thumbs
        if self.material:
            mat = self.find()
            mats = [mat] if mat is not None else []
        else:
            mats = list(bpy.data.materials)
        thumbs.regenerate([common.material_key(m) for m in mats])
        common.tag_redraw(context)
        self.report({"INFO"}, "Regenerating "
                    f"{core.plural(len(mats), 'thumbnail')}")
        return {"FINISHED"}


CLASSES = (
    IOPS_OT_MaterialOpenInShaderEditor,
    IOPS_OT_MaterialsRegeneratePreviews,
    IOPS_OT_MaterialMenu,
    IOPS_OT_MaterialRename,
    IOPS_OT_MaterialDelete,
    IOPS_OT_MaterialDuplicate,
    IOPS_OT_MaterialReplaceWith,
    IOPS_OT_MaterialFakeUser,
)
