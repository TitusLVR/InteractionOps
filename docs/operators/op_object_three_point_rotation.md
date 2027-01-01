# Three Point Rotation

<div class="iops-demo" data-demo="three_point:Onto a slope, three_point_bridge:By points"></div>

Place the selected objects by point pairs, one click per step: move a point onto a point, then optionally align a second pair and roll a third. The originals stay where they are while you work; a ghost of the selection shows each step live, and the click commits it. Nothing is added to the scene and the result is a single undo step. Object Mode; the active object drives, all selected objects (and collection instances) move rigidly with it.

**Hotkey:** Not bound by default — assign a key in *Preferences › iOps › Keymaps*, or run it from the iOps pie / *3 Point Rotation* in the iOps panel.

## Steps

The HUD next to the cursor is a checklist: the row marked ▸ is what to do now, ✓ rows are done, grey rows come next. Every pick is the same gesture: hover your own object to pick a point, click to lock it (or just move away, the pick is sticky), hover the target to pick where it goes, click.

1. **Move.** Point A on your object, point A′ on the target. The ghost moves so A sits on A′. No rotation, no flips: identical modules line up as they are. <kbd>Space</kbd> here finishes with a pure move.
2. **Align, by normals + edge (default).** Hover the target face and click: the face you picked A on turns onto it about A′, and the edge nearest to A rolls onto the target edge nearest to the cursor (<kbd>Alt</kbd>+wheel cycles the target edge). <kbd>F</kbd> flips between faces meeting and facing the same way. The click finishes. <kbd>R</kbd> cycles the mode: *by points* asks for a second pair, point B on the ghost and B′ on the target, and turns about A′ until the ray A′→B lies on A′→B′; *by normals* is the minimal turn with no roll.
3. **Roll, by points only.** Point C on the ghost, C′ on the target. The ghost turns about the axis A′→B′ until C lies in the plane of A′, B′, C′. The click finishes.

<kbd>Backspace</kbd> steps back, <kbd>Space</kbd> / <kbd>Enter</kbd> applies what is committed (plus the pending step, if any), <kbd>Esc</kbd> cancels.

## Controls

| Key | Action |
| --- | --- |
| <kbd>LMB</kbd> | On your object: lock the point. On the target: commit the step (Move A→A′, Align B→B′, Roll C→C′) |
| <kbd>R</kbd> | Align by: normals + edge (default) / points / normals |
| <kbd>F</kbd> | Facing: faces meet / same side (normals modes) |
| <kbd>Alt</kbd>+Wheel | Roll edge: next / previous on the target face (normals + edge) |
| <kbd>S</kbd> | Snap to vertices / edge midpoints / face center (off = raw surface point) |
| <kbd>Backspace</kbd> | Step back |
| <kbd>0</kbd> | Reset everything |
| <kbd>H</kbd> | Show / hide the help legend |
| <kbd>Space</kbd> / <kbd>Enter</kbd> | Apply |
| <kbd>Esc</kbd> / <kbd>RMB</kbd> | Cancel |

## Tips

- Snapping is screen-space: a vertex, edge midpoint or face center is picked when the cursor is within a few dozen pixels of it, otherwise the face center is used. Once a point is picked on a face, sliding across that face or off the object keeps it.
- Everything in the viewport is drawn in the iOps theme roles, like Cursor Place: the face and snap point under the cursor are *Closest*, a pick you have made (the sticky point, A′, the A′→B′ axis) is *Locked*, where a pick is going to land is *Preview*, and the moving selection is the *Ghost Preview* tint with a wire that shows through the target, so you see where it goes even inside geometry.
- The HUD lists the steps, the align mode and the total rotation angle. A degenerate pick (a point on the pivot or on the roll axis) is reported as an error and leaves the ghost where it was.
- Works on collection instances (kitbash): hovering instanced geometry picks the instancing Empty.

## HUD
Rows next to the step checklist: **Align** (<kbd>R</kbd>), **Snap** (<kbd>S</kbd>) and **Rotation** always; **Facing** (<kbd>F</kbd>) and **Roll Edge** (<kbd>Alt</kbd> + Wheel) in the Align step of the normals modes; **Error** when a pick is degenerate. The help legend (<kbd>H</kbd>) lists every key, hidden until you press it.
