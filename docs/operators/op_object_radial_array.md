# Radial Array

<div class="iops-demo" data-demo="radial_array:Bolts on a flange, radial_array_fan:Fan blades"></div>

Arranges copies of the selected objects around a pivot with a live preview in the viewport. Choose a full circle or an arc, drag the radius, lock out individual slots you don't want, and pick between duplicates, instances or moving the originals into place. Use it instead of the Array modifier when you need a real rotational layout with per-copy control, or when the axis comes from the 3D cursor or the active object. Object Mode; the active object marks the first slot.

**Hotkey:** Not bound by default — assign a key in *Preferences › iOps › Keymaps*, or run it from the iOps pie / operator search. Also available: iOps Pie › **Radial Array**, and as a slot in the iOps Edit pie.

## Controls
| Key | Action |
| --- | --- |
| <kbd>Space</kbd> / <kbd>Enter</kbd> | Apply |
| <kbd>Esc</kbd> / <kbd>RMB</kbd> | Cancel |
| <kbd>H</kbd> | Show / hide the help legend |
| <kbd>Tab</kbd> | More Options: show or hide the rest of the HUD rows |
| <kbd>Q</kbd> | Cycle pivot: Active-Cursor / Median-Cursor / Cursor / Active. Active-Cursor and Median-Cursor take the center and axis from the 3D cursor and lift the circle to the active object or to the median of the selection |
| <kbd>W</kbd> | Cycle arc: 360 / 180 / 90 / 45 / Active to Cursor |
| <kbd>E</kbd> | Axis-offset mode — then drag to slide the array along the axis |
| <kbd>R</kbd> | Cycle alignment: Align / Rotate / Random All / Random X / Y / Z. With the Group source, Align keeps the selection's layout and turns it around the axis as one piece, like Rotate |
| <kbd>D</kbd> | Cycle clone type: Duplicate / Linked / Replace (on a heavy source the first press turns light mode off) |
| <kbd>T</kbd> | Cycle source: Active / Hierarchy / Group / Pool |
| <kbd>A</kbd> | Match — snap the original objects onto the nearest slots (press again to restore) |
| <kbd>G</kbd> | Re-roll the random pool |
| <kbd>S</kbd> | Toggle a clone on the start point |
| <kbd>F</kbd> | Toggle a clone on the end point (arcs only) |
| <kbd>X</kbd> / <kbd>Y</kbd> / <kbd>Z</kbd> | Choose the axis; press again to switch between pivot-local and global |
| <kbd>V</kbd> | Use the view axis |
| <kbd>C</kbd> | Face pick — hover a face and click to snap the 3D cursor to it |
| <kbd>N</kbd> | Show / hide locked clones |
| <kbd>M</kbd> | Lock all slots (or unlock all) |
| <kbd>I</kbd> | Flip the arc to the other side (Active to Cursor) |
| <kbd>B</kbd> | Reset all parameters |
| <kbd>1</kbd>–<kbd>5</kbd> | Rotation step: 1° / 5° / 15° / 45° / 90° |
| <kbd>←</kbd> / <kbd>→</kbd> / <kbd>↑</kbd> | Rotate each clone around its local X / Y / Z by the step (<kbd>Shift</kbd> reverses) |
| <kbd>↓</kbd> | Reset per-clone rotation |
| <kbd>+</kbd> / <kbd>-</kbd> | Count +1 / −1 |
| <kbd>Ctrl</kbd>+Wheel | Count ±1 (±10 with <kbd>Shift</kbd>) |
| <kbd>LMB</kbd> on a clone | Lock / unlock that slot |
| <kbd>LMB</kbd> drag on the ring | Change the radius, or bend the arc |
| <kbd>LMB</kbd> drag on the center | Move the arc center (Active to Cursor) |
| <kbd>Ctrl</kbd>+<kbd>Z</kbd> / <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Z</kbd> | Undo / redo a parameter change inside the tool |
| <kbd>MMB</kbd> / Wheel | Navigate the viewport as usual |

## HUD
Always shown: Count, Pivot (Q), Arc (W), Axis (X / Y / Z). Axis Offset (E), Locked Clones (N) and Match (A) appear while they are in use. **More Options (Tab)** adds Alignment (R), Source (T), Clone Type (D), Start Point (S), End Point (F), Rotation Step (1 to 5) and Local Rotation (Arrows); with More Options off, such a row still shows while its option is away from the default (an alignment other than Align, a source other than Group, a clone type other than Duplicate, Start Point on, an arc that is not a full circle for End Point, a local rotation in use). The setting is remembered. <kbd>H</kbd> opens the help: the full key list, hidden until you press it. <kbd>/</kbd> hides all rows.

## After Enter
- **Adjust Last Operation** (the redo panel) changes count, arc, clone type, alignment, source, start and end point, radius, axis offset, local rotation, seed, pivot and axis of the array just made. Locked clones, the axis and the 3D cursor of the confirmed run are kept.
- The next run starts with the last confirmed settings (count, pivot, arc, axis, clone type, alignment, source, show or hide locked clones, start and end point, rotation step); a remembered Replace comes back as Duplicate, since Replace moves your sources. Radius, axis offset and locked clones always start fresh; <kbd>B</kbd> resets the current run. Turn it off with *Preferences › iOps › Radial Array › Remember Last Settings*.

## Editing an array
Every array (not Replace or Match) gets an Empty, `RadialArray_<name>`, at the arc center with its Z along the axis; the clones are parented to it, so moving or rotating the Empty moves the whole array. Run Radial Array again with the Empty or any of its clones active to edit it: the settings come back and the sources are selected. The ring is rebuilt from the sources, which stay where they are, around the Empty's current position and Z axis: after moving the Empty the radius follows (the distance from the new center to the sources), and the Empty's spin around its Z and its scale are not kept. Enter rebuilds the clones under the same Empty (hand edits to single clones are lost), Esc keeps the old ones; with every clone locked Enter is refused. The sources, anything parented under them and other arrays nested in this one are never deleted. While editing, Replace and Match are not available.

Limitations: an array whose source was deleted cannot be edited. The array keeps a reference to its sources, so a source deleted in the viewport stays in the file's data (without a scene) until the array's Empty is deleted too.

## Heavy sources
A source with more polygons than *Preferences › iOps › Radial Array › Heavy Source Polygons* (50,000 by default, 0 turns it off) starts in light mode: Duplicate makes linked copies and the preview draws bounding boxes so it stays responsive. The Clone Type row says so; <kbd>D</kbd> makes full copies after a warning with the polygon count they add.

## Tips
- The result goes into a new collection named after the source object.
- Locked slots are skipped when you apply — handy for leaving a gap in the circle.
- In Replace mode the original objects are moved into the slots; extra slots become instances.
