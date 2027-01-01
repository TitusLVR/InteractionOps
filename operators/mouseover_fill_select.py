import bpy
import bmesh


class IOPS_MouseoverFillSelect(bpy.types.Operator):
    """Fill select faces at mouseover"""

    bl_idname = "iops.mesh_mouseover_fill_select"
    is_bindable = True
    bl_label = "IOPS Mouseover Fill Select"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return (
            context.object is not None
            and context.object.type == "MESH"
            and context.object.data.is_editmode
        )

    def invoke(self, context, event):
        loc = event.mouse_region_x, event.mouse_region_y
        meshes = [ob.data for ob in context.objects_in_mode_unique_data]
        before = []
        for mesh in meshes:
            bm = bmesh.from_edit_mesh(mesh)
            before.append([[(e.hide, e.select) for e in seq] for seq in (bm.verts, bm.edges, bm.faces)])
        # The selection is hidden for the fill: that makes it a border.
        bpy.ops.mesh.hide(unselected=False)
        bpy.ops.view3d.select(extend=True, location=loc)
        bpy.ops.mesh.select_linked(delimit={"NORMAL", "SHARP"})
        # Not mesh.reveal: it would also show what the user had hidden.
        for mesh, domains in zip(meshes, before):
            bm = bmesh.from_edit_mesh(mesh)
            for seq, states in zip((bm.verts, bm.edges, bm.faces), domains):
                for elem, (hidden, selected) in zip(seq, states):
                    elem.hide = hidden
                    if selected:
                        elem.select = True
            bm.select_flush_mode()
            bmesh.update_edit_mesh(mesh, loop_triangles=False, destructive=False)
        return {"FINISHED"}
