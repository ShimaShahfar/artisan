BLUEPRINT subtask. Apply the engineering rules in your system prompt. Author the engineering keys and submit the complete blueprint with `write_blueprint`.

Original prompt:
{prompt}

Current blueprint (its `asset_brief` is authoritative and automatically preserved; do not re-emit or change it):
{current}

{reference_captions}
Reference images remain in the preceding P0 conversation. Match their proportions, layout and visible mechanisms while respecting explicit user dimensions. Reconcile uncertain inferred values with the evidence; an unconfirmed blueprint number does not override a reference or user requirement.

Workflow:
1. Decompose functional/moving components at the contract's granularity. Preserve recognizable geometry and material differences without turning every visual feature into a separate kinematic part. Fill geometry, dimensions, material and material_class.
2. Use `asset_brief.reference_observations.motion_evidence` as primary evidence for observed joints: convert plain-word axis/range hints into child-local axis, travel, rest and opens. Observed motion pins those joints but does not cap the set: also cover functionally required, unobserved motion from key_interactions and conventional mechanisms, marking uncertain inferences.
3. Write observable acceptance criteria from key_interactions, including the engineering contract's primary-operation and grounded-support requirements. Apply the system mechanism scope: declared motion/behavior does not require inferred hidden valves or internal contact transmission. Remove such inferred requirements from inherited hints/acceptance unless the original user explicitly requests physical mechanism simulation. These guide Coding and Review; do not write implementation code. Author the short target-direction tasks using the contract's task vocabulary and granularity. Malformed tasks currently generate warnings rather than rejection; still author them.
4. Optionally add `decision_provenance` (absent from the worked template). If used, cover every joint and task, plus interactions that materially increase articulation/contact/dynamics complexity. Each record is `{ "target_type": "joint" | "task" | "interaction", "target": "<exact joint name, exact task sentence, or short interaction label>", "source": "prompt_required" | "visually_observed" | "inferred_from_category", "confidence": "high" | "medium" | "low", "evidence": "<specific prompt phrase, reference observation, or inference rationale>" }`. Use prompt_required only for explicit requests, visually_observed only for visible evidence, and inferred_from_category for conventional completion. Low-confidence category inferences remain optional/non-binding unless the original prompt requires the behavior.
5. Fill the worked hinged-box template below, replacing its example values with this object's. Keep the required keys; the optional top-level addition is decision_provenance. Optional fields such as dynamics_intent apply only when their contract conditions hold, not merely because the example includes them.

Authoring reminder: four allowed joint types, child-local unit axes, bounded travel/rest/opens, one root, and explicit support/attachment. Validate any declared coupling or motion_gate against the engineering contract. Submission gates check decidable structural constraints; a green gate does not prove the physical axis sign, pivot placement, visual fidelity or completeness. Check those semantically before PASS.

Blueprint template:
{template}
