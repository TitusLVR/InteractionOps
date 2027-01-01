# In edit mode hides unselected and enters local view, a second run brings them back
# In object mode uses default blende behavior

import bmesh
import bpy

# Marks the elements hidden by this tool (names with a dot are not listed in the UI)
MARK = ".iops_isolate_"


class IOPS_OT_MayaIsolate(bpy.types.Operator):
    """Maya-like isolate selection"""

    bl_idname = "iops.view3d_maya_isolate"
    bl_label = "IOPS Maya Isolate"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        return (
            context.area is not None
            and context.area.type == "VIEW_3D"
            and (context.mode == "OBJECT" or context.mode == "EDIT_MESH")
            and context.view_layer.objects.active is not None
            and context.view_layer.objects.active.type == "MESH"
            and len(context.view_layer.objects.selected) != 0
        )

    def mark_hidden(self, context, update):
        """Set the mark of every element in Edit Mode to update(mark, hidden)."""
        for obj in context.objects_in_mode_unique_data:
            bm = bmesh.from_edit_mesh(obj.data)
            for name in ("verts", "edges", "faces"):
                seq = getattr(bm, name)
                layer = seq.layers.bool.get(MARK + name) or seq.layers.bool.new(MARK + name)
                for elem in seq:
                    elem[layer] = update(elem[layer], elem.hide)

    def reveal_marked(self, context):
        for obj in context.objects_in_mode_unique_data:
            bm = bmesh.from_edit_mesh(obj.data)
            for name in ("verts", "edges", "faces"):
                seq = getattr(bm, name)
                layer = seq.layers.bool.get(MARK + name)
                if layer is None:
                    continue
                for elem in seq:
                    if elem[layer]:
                        elem.hide = False
                        # Its corners may have been hidden by hand since
                        for part in (*getattr(elem, "verts", ()), *getattr(elem, "edges", ())):
                            part.hide = False
                seq.layers.bool.remove(layer)
            bmesh.update_edit_mesh(obj.data)

    def mesh_isolate(self, context):
        in_local_view = context.space_data.local_view is not None
        if in_local_view and any(
            bmesh.from_edit_mesh(obj.data).faces.layers.bool.get(MARK + "faces")
            for obj in context.objects_in_mode_unique_data
        ):
            self.reveal_marked(context)
            bpy.ops.view3d.localview(frame_selected=False)
            return

        # Ours: visible now, or hidden by an earlier run, and hidden afterwards
        self.mark_hidden(context, lambda mark, hidden: mark or not hidden)
        bpy.ops.mesh.hide(unselected=True)
        self.mark_hidden(context, lambda mark, hidden: mark and hidden)
        if not in_local_view:
            bpy.ops.view3d.localview(frame_selected=False)

    def object_isolate(self, context):
        bpy.ops.view3d.localview(frame_selected=False)

    def execute(self, context):
        if context.mode == "OBJECT":
            self.object_isolate(context)
        elif context.mode == "EDIT_MESH":
            self.mesh_isolate(context)

        return {"FINISHED"}
