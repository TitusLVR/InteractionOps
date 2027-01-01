---
hide:
  - navigation
  - toc
---

<div class="iops-home" markdown>

<div class="iops-hero" markdown>
<div class="iops-hero__text" markdown>

# See the result before you click

InteractionOps is a Blender add-on with more than 80 tools for modeling, placing objects, UVs and cleanup. They run in the viewport, draw a live preview on the model and list their keys on screen.

[Install](installation.md){ .iops-go } [All tools](operators.md){ .iops-go .iops-go--plain }

</div>
<div class="iops-reel" markdown>
<video src="video/home/reel.mp4" poster="video/home/reel.jpg" width="1120" height="840" muted loop playsinline preload="metadata" aria-label="Five InteractionOps tools at work in Blender"></video>

- [Radial Array](operators/op_object_radial_array.md){ data-t=0 }
- [Inset](operators/op_mesh_inset.md){ data-t=3.65 }
- [Easy Array](operators/op_easy_mod_array.md){ data-t=6.55 }
- [Falloff Fields](operators/op_mesh_falloff_tools.md){ data-t=10.15 }
- [Hinge](operators/op_mesh_hinge.md){ data-t=13.95 }

</div>
</div>

<section class="iops-group iops-keys" markdown>
<div markdown>

## Six keys that follow what you do

++f1++ to ++f5++ and ++esc++ look at the active object, its mode and the editor under the mouse, and run the action that fits. [What they do everywhere](operators/op_modes.md)

</div>
<div markdown>

| You are in | F1 | F2 | F3 | F4 | F5 | Esc |
| --- | --- | --- | --- | --- | --- | --- |
| Object Mode | Edit vertices | Edit edges | Edit faces | Visual Origin | Match dimensions | |
| Vertices | Vertex menu | Edges | Faces | Origin to selection | | Object Mode |
| Edges | Vertices | Edge menu | Faces | Origin to selection | Connect edges | Object Mode |
| Faces | Vertices | Edges | Face menu | Origin to selection | Align to face | Object Mode |
| Curve | Object Mode | Subdivide | Spline type | Origin to selection | | Object Mode |
| UV Editor | Vertices | Edges | Faces | 2D cursor | UV sync | Cursor to selection |

</div>
</section>

<section class="iops-group" markdown>
<div markdown>

## Cut and shape

Loops, insets and bevels that follow the surface, at the width you point at or type.

</div>

- [![](video/ops/cursor_bisect.webp){ loading=lazy width=480 height=360 } **Cursor Bisect** Cut with a plane that sticks to edges and faces](operators/op_mesh_cursor_bisect.md)
- [![](video/ops/inset.webp){ loading=lazy width=480 height=360 } **Inset** Clean corners, even past the point where sides meet](operators/op_mesh_inset.md)
- [![](video/ops/edge_slide.webp){ loading=lazy width=480 height=360 } **Edge Slide** A new loop at an exact distance from the selected one](operators/op_mesh_edge_slide.md)
- [![](video/ops/shear.webp){ loading=lazy width=480 height=360 } **Shear** Tilt a face around an edge you pick](operators/op_mesh_shear.md)
- [![](video/ops/straight_bevel.webp){ loading=lazy width=480 height=360 } **Straight Bevel** Bevel with straight, even segments](operators/op_mesh_straight_bevel.md)
- [![](video/ops/vert_fuse.webp){ loading=lazy width=480 height=360 } **Vert Fuse** Sew vertices onto the edges next to them](operators/op_mesh_vert_fuse.md)

</section>

<section class="iops-group" markdown>
<div markdown>

## Place and repeat

Move whole objects by their own geometry. No empties, no typed coordinates.

</div>

- [![](video/ops/radial_array.webp){ loading=lazy width=480 height=360 } **Radial Array** Copies around the cursor, with a live count](operators/op_object_radial_array.md)
- [![](video/ops/object_aligner_pattern.webp){ loading=lazy width=480 height=360 } **Object Aligner** Put a part on every place that has the same shape](operators/op_object_aligner.md)
- [![](video/ops/drop_it.webp){ loading=lazy width=480 height=360 data-x=540 } **Drop It** Drop objects onto whatever is below them](operators/op_object_drop_it.md)
- [![](video/ops/drag_snap.webp){ loading=lazy width=480 height=360 } **Drag Snap** Point to point: vertex, edge or face center](operators/op_drag_snap.md)
- [![](video/ops/replace.webp){ loading=lazy width=480 height=360 } **Replace** Swap the selected objects for the active one](operators/op_object_replace.md)
- [![](video/ops/align_between_two.webp){ loading=lazy width=480 height=360 data-x=370 } **Align Between Two** Fill a gap with evenly spaced copies](operators/op_align_between_two.md)

</section>

<section class="iops-group" markdown>
<div markdown>

## Select

Get the faces or objects you mean without clicking each one.

</div>

- [![](video/ops/fill_select.webp){ loading=lazy width=480 height=360 data-x=300 } **Mouseover Fill Select** Flood the area under the mouse](operators/op_mouseover_fill_select.md)
- [![](video/ops/z_ops_select.webp){ loading=lazy width=480 height=360 } **Z Ops** Grow, shrink and bound loops and rings](operators/op_z_ops.md)
- [![](video/ops/select_booleans.webp){ loading=lazy width=480 height=360 data-x=285 } **Select Booleans** Jump from a mesh to its cutters and back](operators/op_object_select_booleans.md)

</section>

<section class="iops-group" markdown>
<div markdown>

## UVs and color

Unwrap and paint on the model itself, with the result on it as you go.

</div>

- [![](video/ops/uv_stripe.webp){ loading=lazy width=480 height=360 } **UV Stripe** Strips of faces become straight UV strips](operators/op_mesh_uv_stripe.md)
- [![](video/ops/uv_pipe.webp){ loading=lazy width=480 height=360 data-x=350 } **UV Pipe** Tubes unwrapped as one straight island](operators/op_mesh_uv_pipe.md)
- [![](video/ops/uv_shortest_mark.webp){ loading=lazy width=480 height=360 } **UV Shortest Mark** Seams along the shortest path](operators/op_mesh_uv_shortest_mark.md)
- [![](video/ops/visual_uv.webp){ loading=lazy width=480 height=360 } **Mesh Visual UV** Move, turn and scale islands on the mesh](operators/op_mesh_visual_uv.md)
- [![](video/ops/assign_vertex_color.webp){ loading=lazy width=480 height=360 } **Assign Vertex Color** Fill the selection with a color or alpha](operators/op_assign_vertex_color.md)
- [![](video/ops/object_color.webp){ loading=lazy width=480 height=360 data-x=80 } **Object Color** Viewport colors, with the recent ones at hand](operators/op_object_color.md)

</section>

<section class="iops-group" markdown>
<div markdown>

## Find mistakes

Overlays that show what is wrong before the model leaves Blender.

</div>

- [![](video/ops/hidden_faces_overlay.webp){ loading=lazy width=480 height=360 data-x=330 } **Hidden Faces** Faces nobody can see from outside](operators/op_mesh_hidden_faces_overlay.md)
- [![](video/ops/zfight_overlay.webp){ loading=lazy width=480 height=360 data-x=330 } **Z-Fight** Faces that overlap in one plane](operators/op_mesh_zfight_overlay.md)
- [![](video/ops/nonplanar_overlay.webp){ loading=lazy width=480 height=360 data-x=310 } **Non-Planar** Faces that are not flat](operators/op_mesh_nonplanar_overlay.md)

</section>

<section class="iops-group iops-group--text" markdown>
<div markdown>

## Around the tools

Most of the interface stays hidden until you press its key.

</div>

- [**Pies**](ui/ui_pies.md) Most tools, one key press and one direction away
- [**Menus and panels**](ui/ui_menus.md) Popups for transform, pivot and snap, modifiers and more
- [**HUD**](ui/ui_hud.md) The readout and the key list of a running tool
- [**Attributes panel**](ui/ui_attributes.md) Edit, preview and manage mesh attributes
- [**Preferences**](preferences.md) Rebind every hotkey, set the colors
- [**GitHub**](https://github.com/TitusLVR/InteractionOps) Source, releases and issues

</section>

</div>
