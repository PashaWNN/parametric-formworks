# Postponed: painted mold regions and shared cutting walls

This document preserves the proposed workflow for future development. It is
not part of the current add-on implementation.

## Goal

Author a complete partition of a master model's surface into named mold parts,
then turn the borders between those regions into editable cutting surfaces that
can divide a surrounding mold block into separate solids.

## Intended authoring model

1. Each mold part has a pull direction.
2. The user paints surface regions, or draws closed borders on the surface, and
   assigns every region of the master mesh to one mold part.
3. An edge separating faces with different part IDs is a parting line.
4. Each parting line generates a wall that starts slightly inside the master
   mesh and extends outside it. The outside portion may be completed or edited
   manually.
5. The complete wall network is an editable cutting complex. It can be
   non-manifold: multiple walls may meet at junction edges, and one interface
   is shared by its two neighboring parts.
6. To produce solids, derive a separately oriented closed boundary for each
   mold part from the shared cutting complex, partition the bounding block, and
   subtract the master object from every resulting block volume.

## Important representation distinction

The editable cutting complex should not itself be treated as one conventional
manifold Boolean cutter. A shared interface exists once in the authoring
structure but contributes opposite-oriented boundary faces to both neighboring
part solids. Final mold pieces therefore need to be constructed or cut per
part from that shared representation.

## Deferred interaction ideas

- Paint mesh faces with the active part ID.
- Draw a closed curve on the surface and flood-fill its interior.
- Derive parting lines from changes in adjacent face IDs.
- Expose junctions and generated wall extensions for manual editing.

The former automatic face assignment and click-to-grow assignment tools were
removed because they did not provide the required control. This concept should
return only as a purpose-built region and cutting-surface workflow.
