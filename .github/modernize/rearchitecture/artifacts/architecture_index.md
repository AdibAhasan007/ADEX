# Architecture artifact index

This index is a navigation aid, **not the full architecture contract**. The YAML artifacts and per-unit files are authoritative for source anchors, contracts, state flows, and decomposition boundaries.

## Global artifacts

- [`unit_graph.yaml`](./unit_graph.yaml) — bounded architecture units, dependencies, and unique source anchors.
- [`wire_contracts.yaml`](./wire_contracts.yaml) — verified HTTP, in-process, persistence, worker, and desktop contracts.
- [`shared_modules.yaml`](./shared_modules.yaml) — shared modules and allowed consumers.
- [`cross_unit_state.yaml`](./cross_unit_state.yaml) — state flows crossing unit boundaries and confirmation markers.
- [`seams.yaml`](./seams.yaml) — observable seams requiring integration or runtime verification.
- [`project-structure.md`](./project-structure.md) — repository shape and measured inventory.
- [`tech-stack.md`](./tech-stack.md) — current technologies and dependencies.
- [`data-model.md`](./data-model.md) — current persistence and entity model.

## Unit artifacts

Each unit directory contains:

- `behavior.yaml` — observed responsibilities, inputs, outputs, invariants, and evidence.
- `bindings.yaml` — source and contract bindings with explicit boundary ownership.
- `unit_decomposition.yaml` — implementation decomposition only; `commit: false` because this scan does not authorize or perform source changes.

Units are intentionally cohesive inventory boundaries, not a proposed rewrite target. Existing source may remain physically centralized in `backend/adix/app.py`; the unit graph records route ownership without claiming that the file is already decomposed.

## Limits of evidence

Static inspection verifies declarations, call paths, schema definitions, and persistence code. It does not substitute for real microphone/owner-verification evidence, clean-machine installer testing, arbitrary generated-code safety, cloud provider availability checks, or production workload testing.
