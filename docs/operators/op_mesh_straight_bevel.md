# Straight Bevel

<div class="iops-demo" data-demo="straight_bevel"></div>

Bevels selected edges with perfectly straight, perpendicular cuts across the neighbouring faces — for corner ridges where the regular bevel bows the new edge or drifts off a true offset. From the same session you can switch to a rounded Percent bevel. Drag or type the offset. Edit Mesh mode.

**Hotkey:** Not bound by default — assign a key in *Preferences › iOps › Keymaps*, or run it from the iOps pie / operator search. Also available: iOps Pie › Straight Bevel.

## Controls
| Key | Action |
| --- | --- |
| Move mouse | Set the offset |
| <kbd>Shift</kbd> + drag | Precise (slow) adjustment |
| <kbd>Ctrl</kbd> + drag | Snap the offset to 0.1 steps |
| <kbd>0</kbd>–<kbd>9</kbd>, <kbd>.</kbd>, <kbd>Backspace</kbd> | Type an exact offset |
| <kbd>B</kbd> | Percent (rounded) bevel preview |
| <kbd>Wheel</kbd> | Segments (Percent only) |
| <kbd>C</kbd> | Clean up coplanar leftovers after the bevel |
| <kbd>S</kbd> | Snap cut endpoints to the chain end vertex |
| <kbd>MMB</kbd> | Navigate the viewport |
| <kbd>H</kbd> | Show / hide the help legend |
| <kbd>LMB</kbd> / <kbd>Enter</kbd> / <kbd>Space</kbd> | Confirm |
| <kbd>Esc</kbd> / <kbd>RMB</kbd> | Cancel |

## HUD

The HUD lists the main options always. Every key works whether its row is shown or not. <kbd>H</kbd> opens the help: the full key list of the operator, collapsed until you press it. <kbd>/</kbd> hides the rows.

| Row | Shown |
| --- | --- |
| Offset, Percent Bevel (B), Cleanup (C), Snap to Endpoint (S) | always |
| Percent Segments (Wheel) | while Percent Bevel is on |

The header shows `Typing: ...` while you type an offset.

## Options
- **Offset** — perpendicular distance from the ridge to the new cut.
- **Mode** — Straight or Percent.
- **Pct Segments** — for Percent mode.
- **Cleanup** — dissolve geometry left coplanar with the alignment faces.
- **Snap to Endpoint** — weld the cut end into the chain end vertex.

## Tips
- The offset is capped so no cut can run past the end of its neighbouring edge.
- <kbd>B</kbd> suits a corner that should become a round bend, such as a mitred duct.
