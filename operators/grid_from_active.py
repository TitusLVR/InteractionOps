import bpy
import numpy as np
from mathutils import Matrix, Vector


class IOPS_OT_ToGridFromActive(bpy.types.Operator):
    """Locations to grid from active"""

    bl_idname = "iops.object_to_grid_from_active"
    is_bindable = True
    bl_label = "To Grid From Active"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        return (
            context.area.type == "VIEW_3D"
            and context.mode == "OBJECT"
            and len(context.view_layer.objects.selected) != 0
        )

    def execute(self, context):
        active = context.view_layer.objects.active
        mx_active = active.matrix_world.copy()

        # The grid runs along the active object's axes. A mirrored one (negative
        # scale) must not read as another rotation.
        axes = mx_active.to_3x3()
        for i, scale in enumerate(active.scale):
            if scale < 0:
                axes.col[i].negate()
        rotation = axes.to_quaternion()
        frame = Matrix.LocRotScale(mx_active.translation, rotation, None)
        to_frame = frame.inverted()

        # A flat active object has no cells on that axis: coordinates stay
        size = np.array(active.dimensions)
        has_cells = size > 1e-6
        cell = np.where(has_cells, size, 1.0)

        # World matrices to end up with; None = stays where it is
        targets = {active: None}
        for o in context.selected_objects:
            if o == active:
                continue
            p = np.array(to_frame @ o.matrix_world.translation)
            p_prime = np.where(has_cells, np.around(p / cell) * cell, p)

            # Already on the grid, up to float noise
            if np.allclose(p, p_prime, rtol=0, atol=1e-5):
                targets[o] = None
                continue
            size_o = [abs(x) for x in o.matrix_world.to_scale()]
            targets[o] = Matrix.LocRotScale(frame @ Vector(p_prime), rotation, size_o)

        # Parents first. What hangs below a moved object is put in its own place again.
        levels = {}
        for o in targets:
            depth, carried, parent = 0, False, o.parent
            while parent:
                depth += 1
                carried = carried or targets.get(parent) is not None
                parent = parent.parent
            levels.setdefault(depth, []).append((o, carried, o.matrix_world.copy()))
        for _depth, level in sorted(levels.items()):
            for o, carried, mx_orig in level:
                if targets[o] is not None:
                    scale = o.scale.copy()
                    o.matrix_world = targets[o]
                    o.scale = scale
                elif carried:
                    o.matrix_world = mx_orig
            context.view_layer.update()

        self.report({"INFO"}, "Aligned to grid from active")

        return {"FINISHED"}
