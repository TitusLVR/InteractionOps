# Per-material menu (the "pie") in the Materials list and shelf

## Intent
The Materials UI has one menu for all materials (Functions). Add a second, small
menu for ONE material, opened from a button next to the user count, so common
single-material operations (rename, delete, ...) are one click away.

## Goals
- A small menu button (COLLAPSEMENU icon) on every material row of the panel list
  and every cell of the viewport shelf, next to the user-count badge.
- Menu items: Rename, Delete, Duplicate, Select Objects Using, Replace With...,
  Fake User (toggle), Mark as Asset / Clear Asset.
- Merge Duplicates appears only when the material has a duplicate family.

## Non-goals
- Gallery and Asset Shelf modes (decided separately, later).
- Batch operations over several materials.

## Constraints
- Linked (library) materials: Rename, Delete, Replace-as-target are disabled or
  hidden; read-only items stay.
- Shelf is gpu-drawn: needs a new `menu` hit region in `hit_test` and a draw call
  through the existing badge/icon primitives and theme roles (no raw gpu squares).
- Public repo: no internal paths or asset names.
- Item labels use full names, no abbreviations.

## Approaches
1. **One operator `iops.material_menu(material, library)`** stores the target in
   module state and calls one `IOPS_MT_material_item` menu; both UIs only fire this
   operator. One menu class, one target path. (Recommended.)
2. A per-UI menu (UIList `layout.menu` plus a separate shelf popup): duplicated
   menus, two places to keep in sync.
3. `context_pointer_set` on the list rows: does not work from the shelf's gpu hit
   test.

Chosen: 1.

## Design
- `operators/materials/item_menu.py`: `iops.material_menu` (sets target, `wm.call_menu`),
  `iops.material_rename` (props popup), `iops.material_delete`, `iops.material_duplicate`,
  `iops.material_replace_with` (reuses remap logic with a fixed source), `iops.material_fake_user`.
  Select Users / Mark Asset / Merge reuse existing operators.
- `IOPS_MT_material_item` in `ui/iops_materials_panel.py` next to the Functions menu.
- List: button after the users count. Shelf: `cell.menu` rect in layout, `menu` kind in
  `core.hit_test`, handled in `events._cell`.
- Registered in the operator registry and `tests/smoke_register.py`.

## Left to the builder
Exact icon rect size/placement in the shelf cell, undo flags, delete confirmation text,
how Replace With picks the target (search popup).
