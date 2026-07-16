# Decisions

## M0

- The PostgreSQL 16 UUIDv7 shim delegates to `pgcrypto.gen_random_uuid()` until native UUIDv7 is available. IDs retain the required UUID type but are not time-ordered during this MVP.
- The API health endpoint is a liveness endpoint in M0; database/Redis readiness is added with the services that depend on them in M1.
- PostgreSQL is published on host port `5433` because the development host uses `5432`. Compose services continue to connect internally at `postgres:5432`; this mapping must not be reverted.
- The M2 pdf.js text-layer worker is loaded from cdnjs. It is acceptable for development, but an offline recording must bundle the worker locally before final demo capture.
