# Decisions

## M0

- The PostgreSQL 16 UUIDv7 shim delegates to `pgcrypto.gen_random_uuid()` until native UUIDv7 is available. IDs retain the required UUID type but are not time-ordered during this MVP.
- The API health endpoint is a liveness endpoint in M0; database/Redis readiness is added with the services that depend on them in M1.
- PostgreSQL is published on host port `5433` because the development host uses `5432`. Compose services continue to connect internally at `postgres:5432`; this mapping must not be reverted.
- The M2 pdf.js text-layer worker is loaded from cdnjs. It is acceptable for development, but an offline recording must bundle the worker locally before final demo capture.

## M2

- Keyboard review is queue-preserving: Verify and Reject advance to the next claim in place, while Edit keeps the current card selected. The reader is not reloaded after V/R, preventing the queue from resetting to card one.

## M5

- The compute worker intentionally has no checkout bind mount. Its image computes and retains pack-scoped MACE chemical potentials at build time; source changes to compute code therefore require rebuilding that service.
- The default worker consumes `default` and the MACE image consumes `compute`. This prevents non-physics workers from claiming runs when their dependencies do not include ASE/MACE.
- MACE remains pinned to the medium model. The compute worker requests eight Torch/BLAS CPU threads, reuses its loaded calculator, and caches an exactly matching relaxed host energy by supercell and force tolerance. It logs all cache use; model-fidelity fallback still requires product-owner approval.

## M7

- Knowledge Graph and Research Replay construct graphology graphs with `multi: true`. The MVP intentionally shows parallel property and contradiction edges for the same entity pair; simple graphs reject that legitimate evidence state and crash the client.
- Sigma is constructed with `enableEdgeEvents: true` in both Graph and Replay. Registering `clickEdge` handlers alone is insufficient because Sigma disables edge picking by default.
- The project question appears once as the workspace-header eyebrow, not again in the left rail. This preserves its ambient role without duplicating the same long question on every surface.
- Every interactive control requires at least one real-browser click test before its surface is called complete; API and handler-level checks do not validate browser event configuration.
