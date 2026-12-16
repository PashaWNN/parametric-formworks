# Mold Workflow 0.1.0: milestone A

This is the first implementation of the new extension described in
[the rebuild plan](mold_workflow_rebuild_plan.md). The separate extension ID is
`mold_workflow`; the reference extension remains `formworks_generator`.

## Available now

- Create independent mold projects for several selected meshes in one scene.
- Name projects and directions directly in editable lists.
- Create project-owned arrows from model axes or the current view; rotate them
  in Object Mode or edit their model-frame vector.
- Preserve an evaluated source snapshot, including modifiers and object scale.
- Create a separate editable working copy, with adjustable reduction ratio.
- Duplicate a project with independent meshes, arrows, and stable IDs.
- Retain the last prepared copy while marking affected stages stale after input
  changes. Renaming and selection do not invalidate geometric results.
- Save/reopen authoring data and undo/redo project and direction operations.
- Remove a project's exact owned copies while preserving its source and any
  unrelated objects in its collection.

## Use

1. Install `dist/mold_workflow-0.1.0.zip` and enable **Mold Workflow**.
2. Select one or more master meshes in Object Mode.
3. Open **3D View > Sidebar > Mold Workflow** and click **From Selected**.
4. Choose a project. Its source snapshot and working copy are separate objects
   in that project's collection. The hidden snapshot preserves full resolution.
5. Change **Working Resolution** and click **Rebuild Working Copy** if a lighter
   copy is needed. Rebuilding replaces previous working edits; Blender Undo is
   available. The original master mesh is preserved.
6. Add and rename directions. **Select Arrow** makes an arrow available for
   Blender's rotation tools. Axis presets use the project's source-oriented
   frame, with scaling baked into its snapshot geometry.
7. Use **Check Source Changes** for an explicit full evaluated-geometry check,
   including same-count vertex edits and modifiers.

The stage selector previews the upcoming workflow. Only preparation and named
direction authoring are implemented in this milestone. Analysis overlays,
regions, cellular growth, mold solids, locks, and formworks are later milestones.
The old extension can still supply analysis and formwork generation meanwhile.

`dist/mold_workflow-foundation-demo.blend` contains two prepared projects with
three named directions each. Enable the new extension, then open the file and
use the **Mold Workflow** sidebar to inspect or duplicate either project.

Reduction uses Blender's decimation for the interaction copy. This milestone
does not yet measure its geometric approximation error or transfer regions back
to the source; that verification belongs to region editing. Use full resolution
for any inspection requiring exact source geometry.

The lock setting is already stored with the corrected convention: 0.15 mm full
diameter clearance, equivalent to 0.075 mm radial clearance. Geometry generation
from editable parametric drawings will be implemented in the template milestone.

## Verification and build

The geometry foundation is tested in Blender 5.0.1. The test exercises two
projects, a mirrored/non-uniformly scaled master, working reduction, independent
duplication, same-count source edits, vector/arrow edits, physical units,
transaction failure, file persistence, undo/redo, and scoped project removal.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 tools/build_mold_workflow.py
/Applications/Blender.app/Contents/MacOS/Blender \
  --factory-startup --background --python-exit-code 1 \
  --python tests/blender_workflow_foundation.py \
  -- --extension-zip dist/mold_workflow-0.1.0.zip
```

There are no external wheel dependencies in milestone A. Future numerical
kernels will be chosen by the cellular prototype and pinned/bundled separately.
