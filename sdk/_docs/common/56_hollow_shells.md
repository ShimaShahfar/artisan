# Hollow Shells And Enclosures

## shells / enclosures / containers MUST be hollow
A part that, in reality, is a hollow shell — a **lampshade**, a cabinet/box
carcass, a casing, a cup/bowl, a dome, a housing — must be modeled HOLLOW
(thin-walled, with the real opening), NOT as a stack of solid primitives.
Stacking solid `Cylinder`/`Box` for a container is wrong: it looks like a solid
drum, hides whatever belongs inside, and creates spurious overlaps with the
contents. Build hollow via (pick what fits, prefer cadquery for shells):

- **cadquery `.shell()`** — the canonical way. Make the solid, open one face,
  shell to a wall thickness, e.g. a lampshade:
  ```python
  import cadquery as cq
  from sdk import mesh_from_cadquery
  shade_solid = cq.Workplane("XY").circle(0.075).workplane(offset=0.11).circle(0.045).loft()
  shade = shade_solid.faces("<Z or >Z").shell(-0.003)  # open both ends, 3mm wall
  shade_mesh = mesh_from_cadquery(shade)
  ```
- **`boolean_difference(outer, inner)`** — subtract a slightly smaller inner
  shape to leave thin walls + a cavity.
- **`LatheGeometry`** with a thin two-sided profile — natural for a conical
  shade (surface of revolution).
- **`cut_opening_on_face(shell, face=..., opening_profile=..., depth=...)`** —
  add an opening throat to an already shell-like mesh.

The thing that belongs inside (a **bulb** in a shade, items in a cabinet) is a
separate part placed in the **cavity** — with the shade hollow it will not
overlap the walls. Study `find_examples("enclosure")` / `find_examples("shell")`
(a_parametric_enclosure, shelling_to_create_thin_features, the_classic_occ_bottle,
lego_brick) before building any container/shade.

