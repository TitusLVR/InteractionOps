# Spline Type

<div class="iops-demo" data-demo="curve_spline_type"></div>

Convert the selected spline points to Poly, Bezier or NURBS with one keypress. The HUD shows the type of the selected splines while you decide, or Mixed when they differ. Edit Curve mode.

**Hotkey:** Not bound by default — assign a key in *Preferences › iOps › Keymaps*. Also available: Edit Pie › *Spline Type* (curve in Edit Mode, <kbd>F3</kbd> slot).

## Controls
| Key | Action |
| --- | --- |
| <kbd>F1</kbd> | Convert to Poly |
| <kbd>F2</kbd> | Convert to Bezier |
| <kbd>F3</kbd> | Convert to NURBS |
| <kbd>A</kbd> | Toggle *Use handles* (keep handle shapes on conversion); moved here from <kbd>H</kbd> |
| <kbd>H</kbd> | Show / hide the help legend |
| <kbd>MMB</kbd> / Wheel | Navigate the viewport |
| <kbd>Esc</kbd> / <kbd>RMB</kbd> | Cancel |

## HUD

Rows: Spline Type (F1 / F2 / F3) (the current type) and Handles (A). Help (<kbd>H</kbd>) is collapsed at the start and lists every key of the tool; <kbd>/</kbd> hides the HUD rows.

## Tips
- Toggle *Use handles* (A) before pressing F1–F3; the conversion happens immediately.
- With *Use handles*, NURBS keeps the shape. Poly turns every handle into an extra corner point.
