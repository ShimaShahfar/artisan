# Placement Reference: Sources, Composition, And Compatibility

Read `50_placement.md` first for the required frame/bind/clearance contract.
This page retains advanced recipes; it does not replace final compile/QC.

## Binding Identity And Provenance

A Visual may have `visual_uid is None` immediately after
standalone construction or `Part.visual()`; the next model-owned validation,
binding, or collision compile assigns a monotonic write-once UID. Binding retains
evidence records for the final pose and every chained solve step. Rebinding marks
the earlier record superseded; active element and ancestor-joint records can then
be retained as compile-time overlap evidence. The default compile text does not
expand those records or print Stable Visual UIDs. It may show one neutral
`placement_evidence` line only for one exact direct Visual-to-Visual match; complete
UID, bind, provenance, and orientation facts remain in
`reports/compile_findings.json`.

## Anchor Source Provenance

Anchor source kinds distinguish exact elements from aggregate Part bounds. Primitive/Visual selectors are
`analytic_face/edge/corner`; Part selectors are
`part_bounds_face/edge/corner`; CadQuery, verified surface, Mesh feature,
semantic, bounds, explicit, and internal mount producers carry their corresponding
typed source. A plane-like Anchor is not automatically an analytic face.
Geometry eligibility uses `source_kind`; stable identity matching uses
`owner_kind` plus the complete canonical `owner_ref`. These fields are orthogonal.

When both sides of `attach` come from analytic or CadQuery faces and their resolved
mating normals have dot product greater than `0.999`, the provenance step records
both normals, the dot, commanded `axis_map`, and resolved relative basis/RPY. This
is measurement evidence only. Antiparallel faces, Part bounds, surfaces, Mesh
patches, semantic/bounds/explicit anchors, and internal planes do not emit it.

### Building The Host And Seating The Subject In One Pass

The short recipe in `50_placement.md` starts with a simple host. This recipe builds
both in one file: the host is fabricated a few lines earlier, so at seating time
its numbers are still on screen and the dependent coordinate is one addition
away. That addition is the relation. Author it as one.

```python
from sdk import (
    AnchorSelector,
    ArticulatedObject,
    Box,
    FrameRef,
    Origin,
    PlacementTarget,
    anchor,
    attach,
)

model = ArticulatedObject(name="incubator")

# --- Pass 1: FABRICATE. The host's own geometry, in the part's own frame. ---
body = model.part("body", est_mass_kg=9.0)
body.visual(Box((0.62, 0.42, 0.26)), name="shell")
deck = body.visual(
    Box((0.58, 0.38, 0.014)),
    origin=Origin(xyz=(0.0, 0.0, 0.083)),  # the deck's own place inside the body
    name="deck",
)

# --- Pass 2: ASSEMBLE. Every dependent pose is a query against what Pass 1 built. ---
frame = FrameRef.part_local(body)  # the owning PART, on BOTH anchors

cover = body.visual(Box((0.10, 0.07, 0.008)), name="port_cover")
seat = attach(
    anchor(cover, AnchorSelector.face("-z"), frame=frame),
    anchor(deck, AnchorSelector.face("+z"), frame=frame),
    axis_map={"+z": "-z", "+x": "+x"},
    uv_offset=(0.17, 0.0),  # along the deck's own +x, measured from its face center
    clearance=0.001,  # a real gasket line, not a fudge
)
model.bind_placement(PlacementTarget.visual(cover), seat)

seated_origin = cover.origin  # Origin(xyz=(0.17, 0.0, 0.095))
```

`0.095` is `0.083 + 0.007 + 0.001 + 0.004`: the deck's height, half its
thickness, the gasket line, half the cover. Every term was typed on a line
above, which is exactly what makes the sum a relation rather than a design
decision. Written as a literal it decouples: change the deck to 0.018 thick and
the cover sinks into it, silently, with no compile error to catch it.

So fabricate first, assemble second:

- **Pass 1 — fabricate.** Each part's own geometry in its own frame. An
  `Origin(...)` for a part's internal offset — the deck inside the body — is
  correct here and stays.
- **Pass 2 — assemble.** Every pose that follows another element is an Anchor
  query against the geometry Pass 1 built, including two visuals in one part.

Both passes live in the same script; the split is derivation order, not file
count. The frame rule from the previous section still governs:
`frame=FrameRef.part_local(body)` — the owning Part — on BOTH anchors.

### Edge-To-Edge Attach

This incubator support follows both deck depth and deck height. No coordinate is
retuned when the deck changes:

```python
frame = FrameRef.part_local(body)
result = attach(
    anchor(support, AnchorSelector.edge("+y", "-z"), frame=frame),
    anchor(deck, AnchorSelector.edge("+y", "+z"), frame=frame),
    axis_map={"+x": "+x", "+y": "-y"},
)
model.bind_placement(PlacementTarget.visual(support), result)
```

## Span And Composition

`gap(...)` is a query and writes no pose. `center_between(...)` writes one
translation line. The Dolly connector derives both length and center:

```python
frame = FrameRef.part_local(undercarriage)
start = anchor(central_riser, AnchorSelector.face("+y", uv=(0.5, 0.3125)), frame=frame)
end = anchor(support_bridge, AnchorSelector.face("-y"), frame=frame)

neck = undercarriage.visual(
    Box((0.080, gap(start, end), 0.025)),
    # center_between writes ONLY the y line, so the seed must supply x and z.
    # Seed them from the host feature the connector starts at, not a magic triple.
    origin=Origin(xyz=start.pose.position),
    name="central_rail_neck",
)
result = center_between(neck, start, end, axis=(0.0, 1.0, 0.0), frame=frame)
model.bind_placement(PlacementTarget.visual(neck), result)
```

Chain orthogonal operations explicitly:

```python
r1 = snap(
    drawer,
    against=[back_panel],
    direction=(0.0, -1.0, 0.0),
    gap=0.001,
    frame=joint_frame,
)
r2 = center_between(
    drawer,
    left_inner,
    right_inner,
    axis=(1.0, 0.0, 0.0),
    frame=joint_frame,
    from_placement=r1,
)
```

`snap(...)` searches only the explicit `against=` set and moves on one normalized
line. Equal nearest targets raise `ambiguity`. If `max_travel` is insufficient,
the error reports `blocked_by`, achieved travel, and deficit. It does not inspect
the rest of a partially built model.

## Shared Generator Specs

Frozen shared specs use immutable constructors, not model binding. One returned
`HingePin` still drives both hinge halves and the joint:

```python
mount = anchor(cleat, AnchorSelector.face("+y"), frame=part_frame).offset(
    translate=(0.003, 0.007, 0.0)
)
pin = HingePin.from_anchor(
    mount,
    axis=mount.pose.axis("-x"),
    length=0.05,
    knuckle_count=5,
    pin_diameter=0.006,
    knuckle_diameter=0.010,
    clearance=3e-4,
)
pin_axis = semantic_anchor(pin, "pin_axis")
```

`HingePin.from_edge(edge_anchor, ...)` is a convenience over the same kernel and
accepts only an axis Anchor. `semantic_anchor(rail, "runner_axis")` exposes a
`SlideRail` axis through the same `Anchor` type.

## Mesh Source Rules

Anchor consumers are source-independent, but feature extraction is not.

### Verified Surface

```python
mount = surface_anchor(mesh_visual, direction=(0.0, 0.0, 1.0), frame=part_frame)
```

`surface_anchor(...)` queries in source-local coordinates and transforms the
completed frame afterward. `point_hint` and `direction` are mutually exclusive.
This route works for unannotated Meshes when the requested surface point is
unique.

### Bounds Are Not Contact Features

```python
diagnostic_corner = bounds_anchor(mesh, AnchorSelector.corner("+x", "+y", "+z"))
```

`bounds_anchor(...)` explicitly returns a synthetic AABB feature. It is useful for
measurement/layout, but a rounded or hollow Mesh's bounds face/edge/corner may be
far from real material. Do not silently use it as a mount contact.

### Strict Geometric Features

```python
patch = mesh_feature_anchor(mesh, "planar_patch", direction=(0.0, 0.0, 1.0))
edge = mesh_feature_anchor(mesh, "feature_edge", point_hint=(0.2, 0.1, 0.0))
corner = mesh_feature_anchor(mesh, "feature_corner", point_hint=(0.2, 0.1, 0.3))
```

These selectors use planar facets or sharp-feature topology, not raw triangle
indices. Rounded meshes normally return `no-feature`; multiple equally valid
features return `ambiguity`; a planar patch whose centroid lies in a hole is
rejected. On either failure, use a verified surface point or explicit fallback.

### Controlled Blender Semantic Anchors

A Mesh authored by the current task through `run_blender` may declare stable
semantic frames in the same script. After modifiers and decimation, the driver
validates and stages the sidecar. Resolve it with:

```python
mount = semantic_anchor(mesh_visual, "mount_face", frame=part_frame)
axis = semantic_anchor(mesh_visual, "pin_axis", frame=part_frame)
```

An external or legacy OBJ without that controlled sidecar cannot invent semantic
names from triangle indices.

### Explicit Fallback

```python
mount = explicit_anchor(
    mesh_visual,
    RigidFrame(position=(0.12, -0.03, 0.08)),
    frame=part_frame,
    kind="point",
)
```

For a host-dependent pose, use `explicit_anchor(...)` with a known design frame
when automatic feature selection is `no-feature` or `ambiguity`, then bind the
relation. A hand-written `Origin(...)` remains correct for independent fabrication
offsets, not a substitute for a failed host query or a guessed dependency.
`explicit_anchor` defaults to `kind="point"`: attaching a point without
`axis_map` translates the subject and preserves its orientation. A point cannot
be used with `axis_map`; use `kind="plane"` or `kind="axis"` when the authored
frame defines the mating plane or axis. `kind="frame"` is not supported.

## CadQuery BRep Anchors

CadQuery source models retain exact topology before tessellation:

```python
mount = cadquery_anchor(
    cq_model,
    AnchorSelector.face("+z", uv=(0.5, 0.5)),
    frame=part_frame,
    subject=visual,
)
```

`cadquery_anchor(...)` selects planar faces by outward normal/support location
and resolves edge/corner adjacency from BRep topology, never transient face
indices. Multiple support faces and UV points in holes fail explicitly.

## Compatibility APIs

Existing code remains valid:

- `surface_frame(...)` is the compatibility view of `surface_anchor(...)`.
- `place_on_surface(...)`, `place_on_face(...)`, and `place_on_face_uv(...)`
  retain their signatures and now use the shared Anchor/rigid-frame math.
- `wrap_mesh_onto_surface(...)` and `wrap_profile_onto_surface(...)` retain their
  specialized deformation behavior over the shared surface query.
- `align_centers(...)` retains its selected-axis AABB contract.
- `proud_for_flush_mount(...)` is deprecated. New code should attach an explicit
  child support Anchor with `clearance=`; the old helper remains as a v0 shim.
- Legacy `place_on_face_uv(...)` still clamps UV and margin values for
  compatibility. New `AnchorSelector` values are strict.

