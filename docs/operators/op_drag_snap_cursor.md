# Drag Snap Cursor

<div class="iops-demo" data-demo="drag_snap_cursor"></div>

Point-to-point move driven by the 3D Cursor. Hold <kbd>Q</kbd> and drag the cursor onto a source vertex, hold <kbd>Q</kbd> again and drag it onto the target vertex, then press <kbd>Q</kbd> once more — the selected objects are moved by the resulting offset. Handy for exact alignment between two objects in Object Mode.

**Hotkey:** Not bound by default — assign a key in *Preferences › iOps › Keymaps*, or run it from operator search.

## Controls
| Key | Action |
| --- | --- |
| <kbd>Q</kbd> (hold + drag) | Snap the 3D Cursor to the vertex under the mouse; release to place the point |
| <kbd>Q</kbd> (third press) | Move the objects and finish |
| <kbd>MMB</kbd> / Wheel | Navigate the viewport |
| <kbd>Esc</kbd> / <kbd>RMB</kbd> | Cancel |
| <kbd>H</kbd> | Show / hide the help legend |

## HUD

Only the title: the tool has no options. The help lists Q, LMB and Esc / RMB. Help (<kbd>H</kbd>) is collapsed at the start and lists every key of the tool; <kbd>/</kbd> hides the HUD rows.

## Tips
- The status bar tells you which step you are on (point A, point B, finish).
- Cancelling after the first point leaves the 3D Cursor where you snapped it.
