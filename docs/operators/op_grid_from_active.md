# Grid from Active

<div class="iops-demo" data-demo="grid_from_active"></div>

Snaps every selected object onto a grid built from the active object: the active object's location is the grid origin and its bounding-box size is the cell size. Use it in Object Mode to line up modular kit pieces that are not 1 m cubes.

**Hotkey:** Not bound by default — assign a key in *Preferences › iOps › Keymaps*, or run it from the iOps pie / operator search. Also available: iOps Pie › **To Grid From Active**.

## Tips
- Select the pieces to align, then make the reference piece active.
- The active object needs a real size on every axis you care about. On an axis where it is flat, positions stay as they are.
- The grid follows the active object's rotation, so a stack at an angle works as it is.
- Every object that moves also takes over the rotation of the active object. Scale and parent stay.
