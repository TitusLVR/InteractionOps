# Inset

<div class="iops-demo" data-demo="inset"></div>

Insets the selected faces without the flipped or overlapping geometry the regular inset produces when pushed too far. Every boundary edge moves inward at the same speed; where opposite sides meet, the region cleanly collapses into a ridge or a point instead of self-intersecting. Drag for thickness, hold Ctrl for depth, or type exact values. Edit Mesh mode.

**Hotkey:** Not bound by default — assign a key in *Preferences › iOps › Keymaps*, or run it from the iOps pie / operator search. Also available: iOps Pie › Inset.

## Controls
| Key | Action |
| --- | --- |
| Move mouse | Set thickness |
| <kbd>Shift</kbd> | Precise (slow) adjustment |
| <kbd>Ctrl</kbd> + move | Set depth instead of thickness |
| <kbd>0</kbd>–<kbd>9</kbd>, <kbd>.</kbd>, <kbd>-</kbd>, <kbd>Backspace</kbd> | Type an exact thickness |
| <kbd>I</kbd> | Region / Individual faces |
| <kbd>C</kbd> | Allow collapse on / off |
| <kbd>B</kbd> | Inset from open borders on / off |
| <kbd>U</kbd> | UV Stripe on / off |
| <kbd>MMB</kbd> / <kbd>Wheel</kbd> | Navigate the viewport |
| <kbd>H</kbd> | Show / hide the help legend |
| <kbd>LMB</kbd> / <kbd>Enter</kbd> | Confirm |
| <kbd>Esc</kbd> / <kbd>RMB</kbd> | Cancel |

## HUD

The HUD lists the main options always. Every key works whether its row is shown or not. <kbd>H</kbd> opens the help: the full key list of the operator, collapsed until you press it. <kbd>/</kbd> hides the rows.

| Row | Shown |
| --- | --- |
| Thickness, Mode (I), Collapse (C), Boundary (B) | always |
| Depth (Ctrl + Mouse) | while it is not zero |
| UV Stripe (U) | while on |

The header shows `Typing: ...` while you type a thickness.

## Options
- **Thickness** — inward offset; negative values outset.
- **Depth** — push the new inner faces along the normal.
- **Mode** — one inset per connected group of faces (Region) or one per face (Individual).
- **Allow Collapse** — let the inset run past the point where sides meet. Off keeps it clamped like a normal inset; the preview turns to the warning colour when clamped.
- **Boundary** — also inset from open mesh borders.
- **UV Stripe** — unwrap the new walls between the original boundary and the new contour as one straight, even strip per boundary loop in the active UV map (a UV map is created when the mesh has none); for a negative thickness the new outer ring is unwrapped. U runs along the loop and V across it, from the original boundary (V = 0) to the new contour, at one shared scale; the triangles where the inset collapsed are straightened into the strip, and each loop is cut open at its sharpest corner. A region with a hole gives one strip for its outer loop and one for the hole. Off by default.
- **Select** — a row of two toggles in the redo panel for what stays selected after the inset: **Inner**, the inner faces (the original faces for a negative thickness), and **Walls**, the new walls between the original boundary and the new contour (the new outer ring for a negative thickness). Inner is on and Walls off by default. With either on, the mesh is left in face select mode.
- **UV Stripe settings** — the strip is laid out with the settings UV Stripe was last used with (mode, orientation, Straight Sides, Ends, Stretch Limit, Balance, seams, random offset; the sides clicked in the interactive mode are UV Stripe's own): set them once in [UV Stripe](op_mesh_uv_stripe.md) and they apply here too. Merge Doubles and Split at Seams do not apply to the new faces, and Active lays the strip out In Place unless the active face is one of them.

## Tips
- Interior faces the inset has not reached yet are kept as they are.
- The new inner faces stay selected so you can chain another operation right away.
- Selections that wrap around more than half a turn (most of a cylinder) are skipped with a warning.
