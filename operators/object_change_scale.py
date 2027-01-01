import bpy
from mathutils import Matrix, Vector


class IOPS_OT_ChangeScale(bpy.types.Operator):
    """Change object scale while maintaining dimensions"""
    
    bl_idname = "iops.object_change_scale"
    bl_label = "Change Scale"
    bl_description = "Set the object's scale to a new value while retaining its dimensions"
    bl_options = {"REGISTER", "UNDO"}
    
    scale: bpy.props.FloatVectorProperty(
        name="Scale",
        description="New scale values",
        default=(1.0, 1.0, 1.0),
        min=0.0001,
        soft_max=10.0,
        subtype='XYZ',
    )
    
    @classmethod
    def poll(cls, context):
        return (
            context.area.type == "VIEW_3D"
            and context.mode == "OBJECT"
            and len(context.view_layer.objects.selected) > 0
        )
    
    def invoke(self, context, event):
        # Initialize scale with the active object's current scale if available
        if context.active_object:
            self.scale = context.active_object.scale.copy()
        return context.window_manager.invoke_props_dialog(self)
    
    def draw(self, context):
        layout = self.layout
        layout.prop(self, "scale")
    
    def _scale_data(self, mesh, factor):
        """Scale mesh data to maintain visual dimensions"""
        mesh.transform(Matrix.Diagonal(factor).to_4x4(), shape_keys=True)
        if factor.x * factor.y * factor.z < 0:
            mesh.flip_normals()  # mirrored data is inside out
        mesh.update()
    
    def execute(self, context):
        selected_objects = context.view_layer.objects.selected
        
        # Store original mode states
        original_active = context.active_object
        objects_in_edit_mode = []
        selected = set(selected_objects)
        kept = []
        
        # Check which objects are in edit mode and exit temporarily
        for obj in selected_objects:
            if obj.mode == 'EDIT':
                objects_in_edit_mode.append(obj)
                with context.temp_override(object=obj):
                    bpy.ops.object.mode_set(mode='OBJECT')
        
        try:
            # One factor per mesh, the active object decides first
            factors = {}
            for obj in sorted(selected_objects, key=lambda o: o != original_active):
                if obj.type != 'MESH' or obj.data in factors:
                    continue
                
                # Calculate scale factor to maintain dimensions
                # current_visual = obj.scale * data
                # target_visual = new_scale * new_data
                # We want current_visual == target_visual
                # obj.scale * data = new_scale * new_data
                # new_data = data * (obj.scale / new_scale)
                # An axis scaled to 0 is left alone: the data would be lost
                factors[obj.data] = Vector([
                    old / new if old else 1.0 for old, new in zip(obj.scale, self.scale)
                ])
            
            for mesh, factor in factors.items():
                self._scale_data(mesh, factor)
            
            # Every user of these meshes gets the scale that keeps its look
            rescaled = [obj for obj in bpy.data.objects if obj.type == 'MESH' and obj.data in factors]
            for obj in rescaled:
                new_scale = Vector([s / f for s, f in zip(obj.scale, factors[obj.data])])
                if all(abs(a - b) <= 1e-5 * b for a, b in zip(new_scale, self.scale)):
                    new_scale = self.scale.copy()
                elif obj in selected:
                    kept.append(obj.name)
                obj.scale = new_scale
            
            # Children stay as they are in the world
            for child in bpy.data.objects:
                parent = child.parent
                if parent and parent.type == 'MESH' and parent.data in factors and child.parent_type == 'OBJECT':
                    child.matrix_parent_inverse = (
                        Matrix.Diagonal(factors[parent.data]).to_4x4() @ child.matrix_parent_inverse
                    )
        
        finally:
            # Restore edit mode for objects that were in edit mode
            for obj in objects_in_edit_mode:
                if obj and obj.name in context.scene.objects:
                    if obj in context.selected_objects:
                        with context.temp_override(object=obj):
                            bpy.ops.object.mode_set(mode='EDIT')
            
            # Restore original active object if it still exists
            if original_active and original_active.name in context.scene.objects:
                context.view_layer.objects.active = original_active
        
        scale_str = f"X: {self.scale.x:.3f}, Y: {self.scale.y:.3f}, Z: {self.scale.z:.3f}"
        if kept:
            self.report({"WARNING"}, f"Scale changed to {scale_str}. Other scale, to keep the look: {', '.join(kept)}")
        else:
            self.report({"INFO"}, f"Scale changed to {scale_str} while maintaining dimensions")
        return {"FINISHED"}

