# Decisions

## M0

- The PostgreSQL 16 UUIDv7 shim delegates to `pgcrypto.gen_random_uuid()` until native UUIDv7 is available. IDs retain the required UUID type but are not time-ordered during this MVP.
- The API health endpoint is a liveness endpoint in M0; database/Redis readiness is added with the services that depend on them in M1.
