# Testing API

Read `testing` first for Pipeline ownership, allowances and evidence authority.
This page contains the full supported QA method and alias reference.

## Public Types

### `TestFailure`

```python
TestFailure(name: str, details: str)
```

- `name`: recorded check name.
- `details`: failure detail string stored in the report.

### `AllowedOverlap`

```python
AllowedOverlap(
    link_a: str,
    link_b: str,
    reason: str,
    elem_a: str | None = None,
    elem_b: str | None = None,
)
```

- Structured overlap allowance recorded by `allow_overlap(...)`.

### `TestReport`

```python
TestReport(
    passed: bool,
    checks_run: int,
    checks: tuple[str, ...],
    failures: tuple[TestFailure, ...],
    warnings: tuple[str, ...] = (),
    allowances: tuple[str, ...] = (),
    allowed_isolated_parts: tuple[str, ...] = (),
    allowed_overlaps: tuple[AllowedOverlap, ...] = (),
)
```

- `passed`: `True` when no blocking failures were recorded.
- `checks_run`: number of recorded checks.
- `checks`: ordered check names.
- `failures`: blocking failures.
- `warnings`: warning messages and failed warning-tier checks.
- `allowances`: human-readable entries recorded by `allow_*`.
- `allowed_isolated_parts`: names of parts explicitly allowed by `allow_isolated_part(...)`.
- `allowed_overlaps`: structured overlap allowances recorded by `allow_overlap(...)`.

## Construction

```python
ctx = TestContext(model, seed=0)
```

- `model`: the `ArticulatedObject` under test.
- `seed`: deterministic sampling seed for pose-sampled checks.

## Parameter Conventions

These rules apply across most of the API. Method signatures below are
authoritative when a helper differs.

- `link_*`, `part`, `positive_link`, `negative_link`, `inner_link`, and
  `outer_link` accept either a `Part` object or a part name string. The API uses
  both `link` and `part` terminology; both refer to authored parts.
- `elem_*`, `positive_elem`, `negative_elem`, `inner_elem`, and `outer_elem`
  accept either a named `Visual` object or a visual name string belonging to the
  referenced part.
- `axis` must be `"x"`, `"y"`, or `"z"` and always refers to the positive world
  axis direction.
- `axes` accepts `"x"`, `"y"`, `"z"`, combinations such as `"xy"`, or a sequence
  such as `("x", "y")`.
- Distances and tolerances are meters.
- `name` overrides the recorded check name in the final report.
- `max_pose_samples` controls how many sampled articulation poses are checked.
- `contact_tol=None`, `overlap_tol=None`, and `overlap_volume_tol=None` mean
  “use the SDK default”.

## Reporting Helpers

### `report() -> TestReport`

Returns the final report for the checks recorded so far.

### `check(name: str, ok: bool, details: str = "") -> bool`

Records a custom blocking check.

- `name`: report name.
- `ok`: pass/fail result.
- `details`: stored when `ok` is `False`.

### `fail(name: str, details: str) -> bool`

Convenience wrapper for `check(name, False, details)`.

### `warn(text: str) -> None`

Appends a non-blocking warning string to the report.

## Allowance Methods

The complete allowance policy is in `testing`; these methods do not authorize exceptions beyond it.

### `allow_overlap(link_a, link_b, *, reason, elem_a=None, elem_b=None) -> None`

Record a justified, element-scoped real overlap.

### `allow_isolated_part(part, *, reason) -> None`

Record an intentionally loose part; allow each authored part of a loose multi-part group.

### `allow_coplanar_surfaces(link_a, link_b, *, reason, elem_a=None, elem_b=None) -> None`

Record intentional coplanarity for warn_if_coplanar_surfaces.

## Pose and World-Space Queries

### `pose(joint_positions: dict[object, float | Origin] | None = None, **kwargs: float | Origin) -> Iterator[None]`

Temporary pose override context manager.

```python
with ctx.pose({hinge: 0.5}):
    ...

with ctx.pose(hinge=0.5):
    ...
```

- `joint_positions`: mapping of articulation object or joint name to position. Scalar joints use `float`; floating joints use `Origin(...)`.
- `**kwargs`: joint-name shorthand.
- Revolute and continuous positions are radians; prismatic positions are meters. Floating poses use `Origin.xyz` in meters and `Origin.rpy` in radians.
- Positive scalar values follow the configured joint convention: right-hand rule for revolute/continuous, translation along `+axis` for prismatic. Floating articulations do not use `axis`.
- Mimic followers are derived automatically from their source articulation. Pose the source joint, not the mimic follower.
- Restores the previous pose on exit.

When debugging a reversed hinge or slider, compare the closed pose and an
opened/extended pose with `part_world_position(...)`, `part_world_aabb(...)`,
or prompt-specific `expect_*` checks. A good default is to confirm that the
upper-limit pose moves outward/upward in the intended direction, not just that
it avoids overlap.

### `part_world_position(part) -> tuple[float, float, float] | None`

Returns the part origin position in world coordinates for the current pose.

### `link_world_position(link) -> tuple[float, float, float] | None`

Alias for `part_world_position(...)`.

### `part_world_aabb(part) -> tuple[Vec3, Vec3] | None`

Returns the world-space AABB of the full part in the current pose.

### `link_world_aabb(link) -> tuple[Vec3, Vec3] | None`

Alias for `part_world_aabb(...)`.

### `part_element_world_aabb(part, *, elem) -> tuple[Vec3, Vec3] | None`

Returns the world-space AABB of one named visual element on a part.

## Structural Checks

All methods in this section record a named check and return `True` on pass,
`False` on fail.

The first three below ALSO run automatically in the `compile_model` baseline pass
(see the baseline list above) — call them explicitly only to override a tolerance.
Through-motion checks are separate from compile baseline; use them in Review QA under the entry-point policy.

### `fail_if_isolated_parts(*, max_pose_samples=1, contact_tol=None, name=None) -> bool`

Fails when a part group is support-disconnected (floats free of the grounded
body). `contact_tol` defaults to the env/scale-aware contact tolerance; honors
`allow_isolated_part(...)`. Runs in the baseline pass at `max_pose_samples=1`.

### `fail_if_part_contains_disconnected_geometry_islands(*, tol=1e-6, name=None) -> bool`

Fails when a single part's mesh splits into disconnected islands (e.g. a
named-plane extrude bug left orphaned geometry). `warn_if_part_contains_disconnected_geometry_islands(*, tol=1e-6, name=None)`
is the warning-tier variant. Runs in the baseline pass.

### `fail_if_parts_overlap_in_current_pose(*, overlap_tol=None, overlap_volume_tol=None, name=None) -> bool`

Fails on real 3D part interpenetration in the CURRENT (rest) pose. Honors declared
`allow_overlap(...)` allowances. Tolerances default to the env/scale-aware values.
Runs in the baseline pass.

### `fail_if_parts_overlap_in_sampled_poses(*, max_pose_samples=128, overlap_tol=None, overlap_volume_tol=None, ignore_adjacent=False, ignore_fixed=True, name=None) -> bool`

The through-motion penetration assertion: samples up to `max_pose_samples` joint
poses across the articulation ranges and fails if any two parts interpenetrate at
any sampled pose. NOT part of the baseline pass — Review calls it in `qa_tests(ctx)`
to prove parts stay clear as joints move. `ignore_adjacent` skips directly-jointed
neighbors; `ignore_fixed` skips fixed-joint pairs. Honors `allow_overlap(...)`.

### `fail_if_articulation_overlaps(*, max_pose_samples=128, overlap_tol=None, overlap_volume_tol=None, name=None) -> bool`

Like the sampled-poses check but scoped to articulated (moving) pairs, with
adjacency/fixed pairs included in that scope. `warn_if_articulation_overlaps(...)`
is the warning-tier variant.

### `warn_if_overlaps(*, max_pose_samples=128, overlap_tol=None, overlap_volume_tol=None, ignore_adjacent=False, ignore_fixed=True, name=None) -> bool`

Broad warning-tier sampled-pose overlap sensor. Prefer prompt-specific exact
`expect_*` checks first; add this only when a broad overlap sweep answers a
specific uncertainty.

### `fail_if_articulation_origin_far_from_geometry(*, tol=0.015, reason=None, name=None) -> bool`

Fails when an articulation origin is farther than `tol` from nearby geometry.

- `tol`: non-negative absolute tolerance in meters.
- `reason`: optional note recorded as a warning when using a relaxed tolerance.

Available, but not part of the recommended default stack because the tolerance
is absolute rather than scale-aware.

### `warn_if_articulation_origin_far_from_geometry(*, tol=0.015, reason=None, name=None) -> bool`

Warning-tier version of the same check.

### `warn_if_coplanar_surfaces(*, max_pose_samples=32, plane_tol=0.001, min_overlap=0.02, min_overlap_ratio=0.35, ignore_adjacent=True, ignore_fixed=True, name=None) -> bool`

Warning-tier heuristic for suspicious coplanar or nearly coplanar surfaces.

- `plane_tol`: maximum plane separation.
- `min_overlap`: minimum in-plane overlap distance on both in-plane axes.
- `min_overlap_ratio`: minimum overlap area ratio, in `[0, 1]`.
- `ignore_adjacent`, `ignore_fixed`: same meaning as the sampled overlap checks.

Use only when this specific heuristic answers a real uncertainty.

## Exact Assertions

All methods in this section record a named check and return `True` on pass,
`False` on fail.

### `expect_origin_distance(link_a, link_b, *, axes="xy", min_dist=0.0, max_dist=None, name=None) -> bool`

Checks the distance between part origins along the requested axes.

- `min_dist`: inclusive lower bound.
- `max_dist`: optional inclusive upper bound.

### `expect_origin_gap(positive_link, negative_link, *, axis, min_gap=0.0, max_gap=None, name=None) -> bool`

Checks the signed origin-to-origin gap along one positive world axis.

- `positive_link`: object expected on the positive side of the axis.
- `negative_link`: object expected on the negative side of the axis.
- `min_gap`: inclusive lower bound.
- `max_gap`: optional inclusive upper bound.

### `expect_contact(link_a, link_b, *, contact_tol=1e-6, elem_a=None, elem_b=None, name=None) -> bool`

Checks exact minimum distance between two parts or two named elements.

- `contact_tol`: maximum allowed separation to still count as contact.
- `elem_a`, `elem_b`: optional named element scope.

### `expect_gap(positive_link, negative_link, *, axis, min_gap=None, max_gap=None, max_penetration=None, positive_elem=None, negative_elem=None, elem_a=None, elem_b=None, name=None) -> bool`

Checks signed exact-geometry gap along a positive world axis.

- The measured gap is `positive.min[axis] - negative.max[axis]`.
- `min_gap`: inclusive lower bound. If omitted, it is derived from
  `max_penetration`.
- `max_gap`: optional inclusive upper bound.
- `max_penetration`: convenience way to express the allowed overlap depth;
  equivalent to a lower bound of `-max_penetration`.
- `positive_elem`, `negative_elem`: optional named element scope.
- `elem_a`, `elem_b`: accepted as compatibility aliases for
  `positive_elem`/`negative_elem`.

This is the main exact clearance and seating helper.

### `expect_overlap(link_a, link_b, *, axes="xy", min_overlap=0.0, elem_a=None, elem_b=None, name=None) -> bool`

Checks exact projected overlap between two parts or named elements. This is a
footprint/projection check, not a collision/contact check.

- `min_overlap`: required overlap on every requested axis.
- `elem_a`, `elem_b`: optional named element scope.

### `expect_within(inner_link, outer_link, *, axes="xy", margin=0.0, inner_elem=None, outer_elem=None, elem_a=None, elem_b=None, name=None) -> bool`

Checks that one part or named element stays within another on the requested
axes.

- `margin`: allowed slack outside the outer bounds.
- `inner_elem`, `outer_elem`: optional named element scope.
- `elem_a`, `elem_b`: accepted as compatibility aliases for
  `inner_elem`/`outer_elem`.

For nested sliders, use `expect_within(...)` on the non-motion axes and pair it
with `expect_overlap(...)` or `expect_gap(...)` on the slide axis. Do not use
`expect_within(...)` by itself as proof that the moving member still remains
inserted at full extension.

## Coupled-Motion Assertion

### `expect_coupled_motion(follower, driver, *, sense="same", min_ratio=0.0, q0=None, q1=None, name=None) -> bool`

Verifies a declared coupling: driving `driver` from `q0` to `q1` must move
the mimic-driven `follower` in the expected `sense`. Fails when the follower does
not move as its driver moves — exactly the "should be coupled but isn't" defect.
This is the right assertion for meshing gear trains and any driver/follower
linkage (rack-and-pinion, crank-slider, geared shafts).

- `follower`, `driver`: the two coupled articulations (a `Joint`/articulation
  object or its name). Drive the DRIVER; never pose the mimic-driven follower
  directly.
- `sense`: `"same"` or `"opposite"` — the expected relative motion direction.
- `min_ratio`: inclusive lower bound on `|Δfollower / Δdriver|`, expressed in
  FOLLOWER units per DRIVER unit (metres-per-radian for a rotary→linear drive,
  dimensionless for rotary→rotary). Leave at `0.0` to assert only
  direction-and-motion; the exact ratio is already proven by the build-time
  coupling-conformance gate, so QA need only confirm the follower follows.
- `q0`, `q1`: optional explicit driver samples; default to the driver's limits
  (continuous → `0..pi/2`).

The follower must be wired to this driver (`model.couple(driver, follower, ...)`);
an unwired follower, a wrong mimic source, or a mimic-driven driver fails the
check. This confirms kinematic follower motion, not physical force transmission or
dynamic actuation. Per the `testing` mechanism scope, do not add hidden-valve/contact
assertions to justify a coupling unless the original user explicitly requests that
physical mechanism simulation. Remove/rewrite old assertions based only on inferred
internal contact, preserving visible-control operation, attachment, clearance and
coupling/runtime checks. Dynamic-behavior claims require the corresponding runtime,
not this FK assertion or plain URDF alone.

