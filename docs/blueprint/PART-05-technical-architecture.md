# PART 5 — Technical Architecture

> Owner: CTO + Staff Backend Engineer + Staff Frontend Engineer
> Bias declared up front: boring technology, one database, monolith-first. Every exotic choice below had to defeat a boring alternative in writing.

## 5.1 System overview

```
┌────────────────────────────────────────────────────────────────────┐
│  Browser (Next.js SPA-ish app, React 18, TS)                       │
│  TanStack Query cache ── SSE client ── pdf.js ── WebGL graph       │
└───────────────┬────────────────────────────────────────────────────┘
                │ HTTPS (REST + SSE)
┌───────────────▼────────────────────────────────────────────────────┐
│  API service (FastAPI, Python 3.12)  — modular monolith            │
│  ├─ routers/ (REST)          ├─ services/ (domain logic)           │
│  ├─ events/ (outbox pub)     ├─ ai/gateway (tier routing)          │
│  └─ packs/ (domain-pack loader: ontology, templates, parsers)      │
└───────┬───────────────┬──────────────┬─────────────────────────────┘
        │               │              │
┌───────▼──────┐ ┌──────▼──────┐ ┌─────▼─────────────────────────────┐
│ Postgres 16  │ │ Redis 7     │ │ Workers (same codebase, arq)      │
│ +pgvector    │ │ cache/queues│ │ queues: io | cpu | llm | compute  │
│ (all state)  │ │ /streams    │ │ compute = sandboxed ASE container │
└──────────────┘ └─────────────┘ └───────┬───────────────────────────┘
                                         │
                        ┌────────────────┼─────────────────┐
                 ┌──────▼─────┐   ┌──────▼──────┐   ┌──────▼──────┐
                 │ S3/MinIO   │   │ External    │   │ User cluster│
                 │ (artifacts,│   │ APIs: S2,   │   │ (ssh-slurm  │
                 │  PDFs)     │   │ OpenAlex,   │   │  adapter)   │
                 └────────────┘   │ arXiv, LLMs │   └─────────────┘
                                  └─────────────┘
```

**Monolith-first, seams explicit.** One FastAPI codebase serves API and workers (different entrypoints). The seams that could become services later (AI gateway, adapter runners, pack execution sandbox) are already process-isolated or interface-isolated. Microservices at our stage would be paying Conway's tax with no Conway.

## 5.2 Frontend

- **Stack:** Next.js 15 (App Router) + React + TypeScript, Tailwind + shadcn/ui (design tokens per Part 7), TanStack Query (server cache) + Zustand (ephemeral UI state), TanStack Table + Virtual, pdf.js, sigma.js/Cosmograph (WebGL graph), visx for plots, 3Dmol.js for structures.
- **Why Next over pure Vite SPA:** marketing pages + app in one deploy, RSC for read-heavy views later; but the app shell behaves as an SPA (client cache is the source of interactivity — research tools live or die on navigation latency).
- **State discipline:** all server objects live only in Query cache keyed `[project, type, id]`; SSE events invalidate keys (no client-side event application in MVP — refetch-on-invalidate is simpler and our payloads are small). Optimistic updates only for verification actions (the highest-frequency click in the app).
- **Module layout mirrors workspaces:** `app/(project)/[projectId]/{dashboard,literature,extraction,graph,gaps,hypotheses,planner,runs,results,timeline,memory}/` with shared object components in `components/objects/` (ClaimCard, HypothesisCard… — same card renders everywhere an object appears; one component per object type is a hard rule).

## 5.3 Backend

- **FastAPI + Python 3.12.** Python is non-negotiable: the scientific stack (ASE, pymatgen, pint, MACE) is Python; splitting languages between API and science code would double the team's surface area. Async throughout; SQLAlchemy 2 (async) + Alembic; Pydantic v2 models shared between API contracts and worker payloads.
- **Service layer owns invariants** (routers are thin): e.g., `claims.verify()` checks span validity, flips status, writes event, enqueues materializer — one function, one transaction + outbox row.
- **The outbox pattern is load-bearing:** every state mutation writes its event in the same transaction; a relay publishes to Redis Streams. No dual-write bugs, full replayability (the timeline, the graph materializer, and the integrity watcher are all just consumers).
- **Domain packs** (5.12) load at boot: ontology JSON, claim schemas, workflow templates (YAML), Jinja deck templates, parser + cost-model functions. Pack Python executes in a restricted sandbox subprocess (no network, rlimits) — packs are semi-trusted even when we author them; the marketplace future demands this boundary now.

## 5.4 Database

**Postgres 16 for everything stateful** (relational core, JSONB for pack-specific fields, pgvector for embeddings, full-text search). One database because: transactional consistency across objects+events+jobs is the product (provenance chains must never be eventually-consistent), ops surface stays tiny, and our scale (thousands of projects, ~10⁴–10⁵ rows per project) is laughably within Postgres range.

Schema principles (full DDL Part 10): UUIDv7 PKs; every table carries `project_id` (tenant isolation by row, RLS policies from day one — the industrial persona's isolation requirement costs almost nothing now, everything later); soft-delete nowhere except sources (everything else is append-only or status-flipped); `created_by` distinguishes `user:<id>` / `agent:<name>`; JSONB `ext` column on claims/entities/results for pack fields, indexed per-pack via expression indexes.

## 5.5 Vector database

**pgvector, not a dedicated vector DB.** Per-project corpora are 10³–10⁵ chunks; HNSW indexes in pgvector handle this with milliseconds to spare, and we get *filtered* search (project_id, verified-only, type) as plain SQL WHERE — the thing dedicated stores make you contort for. Revisit only if cross-corpus literature-scale search (year 2+, 10⁸ chunks) materializes; that's a separate service with its own product justification, not a migration.

## 5.6 Authentication & authorization

- MVP: email magic-link + Google/GitHub OAuth via Auth.js on the frontend with JWT sessions verified by FastAPI middleware. (Build-vs-buy: Clerk would be faster but adds a vendor in the auth-critical path and complicates future self-hosting; Auth.js keeps us portable. Reasonable people disagree; decided, moving on.)
- AuthZ: project membership roles `owner | editor | viewer | advisor` (advisor = viewer + comment + approve). Enforced in the service layer + Postgres RLS as backstop. Org tier (year 2): SAML/OIDC via WorkOS-class shim, role mapping to lab hierarchies.
- Agents act with a service principal *scoped to a project and a write-target table set* — an agent literally cannot verify a claim or flip a hypothesis status at the permission layer. Defense in depth for the gate map (4.10).

## 5.7 Storage

S3-compatible object store (S3 prod, MinIO dev): PDFs, run artifacts, exports. Content-addressed keys (`sha256/ab/cd/<hash>`) → free dedup, immutability, integrity checks. Metadata (filename, mime, size, source/run linkage) in Postgres. Presigned URLs for all client transfer (API never proxies bytes). Lifecycle: artifacts of deleted projects → 30-day cold hold → purge; legal hold flag for org tier.

## 5.8 Search

Three search problems, three (cheap) answers:
1. **External literature:** federated connectors (5.11-style adapter pattern for sources too) with per-API rate governors and response normalizers.
2. **In-project retrieval (AI + user):** hybrid — Postgres FTS (tsvector, per-language configs) + pgvector cosine, fused by reciprocal rank. One `search_service.query()` used by both the ⌘K palette and the Context Builder (identical retrieval for humans and agents is a debuggability superpower: "why did the AI see this?" = run the same query).
3. **⌘K omnisearch:** typed prefix filters (`c: claims`, `h: hypotheses`, `p: papers`), recent objects, actions.

## 5.9 Caching

Redis: session cache, rate-limit buckets, dashboard aggregates (5-min debounced), LLM response cache (key = prompt-version + context-bundle hash; TTL 24h; saves real money on regenerate-happy users), external-API response cache (respecting per-API ToS). Postgres materialized views for graph adjacency aggregates. HTTP: immutable asset caching; API responses are no-store (freshness > cleverness at our scale).

## 5.10 Events & queues

- **Event system:** outbox table → relay → Redis Streams (`events:<project>` + global). Consumers: graph materializer, Scribe, integrity watcher, SSE fanout, webhook dispatcher (future). Consumer groups with explicit ack; DLQ stream + admin surface. Events are the API for extensions later — design their payloads as public contracts from day one.
- **Queues (arq on Redis):** `io` (external fetches; high concurrency), `cpu` (parsing, embeddings, detectors; process pool), `llm` (gateway-bound; concurrency = provider rate limits; per-project fairness via round-robin), `compute` (simulation containers; strict rlimits, tier quotas). Job records in Postgres (status, attempts, trace links) — Redis is transport, Postgres is truth.
- Why arq over Celery: async-native, tiny, fits FastAPI; Celery's featureset is mostly footguns we'd disable. Why not Kafka/Temporal: our peak event rates are hundreds/sec-project-lifetime, not per-second; Temporal reconsidered when multi-week simulation campaigns (year 2) need durable long workflows — the adapter layer's state machine covers MVP needs.

## 5.11 Simulation Adapter Layer

The contract every execution backend implements:

```python
class SimulationAdapter(Protocol):
    id: str                                   # "mock" | "local-ase" | "ssh-slurm" | ...
    def validate(self, plan: FrozenPlan) -> list[ValidationIssue]: ...
    def estimate(self, plan: FrozenPlan) -> CostEstimate: ...
    def prepare(self, run: Run) -> RunBundle:        # input decks, scripts, manifest
    def submit(self, run: Run, bundle: RunBundle) -> ExternalRef | LocalHandle: ...
    def poll(self, run: Run) -> RunStatus: ...       # idempotent
    def fetch_artifacts(self, run: Run) -> list[ArtifactRef]: ...
    def parse_failure(self, run: Run, logs: str) -> FailureReport: ...
```

- Adapters are *dumb about science*: workflow templates (packs) define steps and parsers; adapters define *how a step executes somewhere*. The cross-product (template × adapter) is validated at plan time (`adapter_requirements` in template YAML).
- `local-ase` worker: container with ASE + MACE-MP-0 + pymatgen pinned; rlimits (default 4 CPU, 8GB, 30 min); no network; input/output via mounted job dir. This container is also the education-tier magic: real physics, zero setup. (Note: MACE-MP weights ~ hundreds of MB; bake into image.)
- `ssh-slurm`: user-scoped encrypted credentials; generates `pw.x`/LAMMPS decks from pack templates; submits; polls (60s); pulls declared outputs only. Failure taxonomy per code family maintained in the pack.
- `mock`: template-shaped synthetic outputs with physically-plausible noise, watermarked `fidelity=mock` end-to-end (3.8 edge case).

## 5.12 Plugin SDK (domain packs; design now, publish year 2)

A pack is a versioned bundle:

```
pack.yaml                 # id, version, display, compat range
ontology/                 # entity subtypes, properties+units, relation subtypes, resolution registries
claims/                   # claim-type JSON schemas + extraction few-shots
templates/                # workflow YAML + Jinja deck templates + cost models (py)
parsers/                  # output parsers (py, sandboxed)
detectors/                # gap-detector rules/exclusions
prompts/                  # domain addenda for each agent
evals/                    # golden sets (yes, packs ship their own evals)
```

Trust model: first-party packs now; marketplace later requires the sandbox (already enforced), signature verification, and a review pipeline. The SDK's real test: pack #2 (computational chemistry / ML-research) must be buildable by one engineer in two weeks without touching core. That's the domain-agnosticism claim made falsifiable — schedule it as a deliberate exercise in month 3.

## 5.13 API specification (shape; contracts in Part 10)

REST, `/api/v1`, resource-oriented, cursor-paginated, project-scoped: `/projects/{pid}/sources|claims|entities|relations|gaps|hypotheses|plans|runs|results|findings|memory|events|searches`. Mutations follow the propose/verify grammar: `POST …/claims/{id}/verify`, `POST …/gaps/{id}/confirm`, `POST …/hypotheses/{id}/status` — verbs are explicit subresources, not PATCH soup, because the verbs *are* the product's semantics. Agent jobs: `POST …/jobs {agent, focus_refs[]}` → job id; progress via SSE `/projects/{pid}/stream` (event types: `object.created|updated`, `job.status`, `run.log`). Errors: RFC 7807 problem+json with stable `code` strings. OpenAPI generated from FastAPI, published, and used to generate the frontend client (types never drift).

## 5.14 Folder structure

```
researchos/
├── apps/web/                     # Next.js (structure in 5.2)
├── server/
│   ├── api/routers/…             # thin HTTP
│   ├── domain/{sources,claims,graph,gaps,hypotheses,plans,runs,results,memory}/
│   │   └── service.py, models.py, events.py     # invariants live here
│   ├── ai/{gateway.py, context_builder.py, agents/, prompts/, evals/}
│   ├── adapters/{base.py, mock.py, local_ase.py, ssh_slurm.py}
│   ├── packs/{loader.py, sandbox.py}
│   ├── workers/{io.py, cpu.py, llm.py, compute.py}
│   ├── infra/{db.py, redis.py, storage.py, outbox.py, auth.py}
│   └── migrations/
├── packs/hydrogen-storage/       # first-party pack (layout in 5.12)
├── packages/contracts/           # OpenAPI + generated TS client + shared JSON schemas
└── deploy/{docker-compose.yml, fly/ or render/, terraform/ (later)}
```

## 5.15 Deployment

MVP/seed: containers on Fly.io or Render — API, worker pool, compute-worker pool (isolated), Postgres (managed: Neon/Supabase-grade), Redis (managed), S3/R2. One `docker compose up` for local dev with MinIO + seeded demo project (the demo seed is a first-class artifact — it powers onboarding, tests, and the hackathon). CI: GitHub Actions — lint, typecheck, unit, integration (compose), eval harness on prompt changes, migration check; deploy on main. Year-2: Terraform, VPC deployment option for industrial tier (the monolith+Postgres shape makes single-tenant deploys genuinely easy — a quiet strategic payoff of boring architecture).

## 5.16 Security

- Transport TLS everywhere; at-rest encryption (managed PG + S3 SSE); SSH keys and API credentials envelope-encrypted (KMS), decrypt-only-in-worker, never in API responses or logs.
- RLS on every project-scoped table; agent principals with table-scoped write grants (5.6); rate limits per user + per project; upload scanning (mime sniff, size caps, PDF sanitization via qpdf).
- Pack sandbox: subprocess, no network, seccomp/rlimits, allowlisted imports.
- **Prompt injection is a real threat model for us:** PDFs are untrusted input that flows into LLM context. Mitigations: extraction outputs are schema-bound (an injected "ignore instructions" can corrupt *a claim's text*, which then faces human verification — the gate map is also the injection firewall); source text is delimited and role-separated in prompts; agents have no tool access during extraction (nothing to hijack); grounding validation catches fabricated refs. Residual risk documented honestly: a malicious PDF can waste a user's verification time, not corrupt the record silently.
- LLM providers: zero-retention API tiers; no training on customer data (contractual); per-tenant provider keys for org tier later. Secrets via platform vaults; no .env in prod. SOC 2 targeted at first enterprise pilot, not before (cost discipline), but audit logging (= the event log) exists from day one.

## 5.17 Testing

- Unit (services, parsers, detectors — pure-function bias makes this cheap); property-based tests for unit conversion and span validation (hypothesis library — nominative determinism).
- Integration: compose-spun stack; golden-path API tests per workspace verb.
- **AI evals as tests** (4.4): golden sets in CI; prompt changes require eval runs; nightly canary against live providers (drift detection).
- Adapter tests: mock always; local-ase against 3 tiny known systems (H₂ molecule, bulk Mg, MgH₂ — asserting energies within tolerance bands of reference values); ssh-slurm against a containerized slurm-in-docker fixture.
- E2E: Playwright on the seeded demo project covering the full lifecycle path (the demo script IS the e2e test — one artifact, two jobs).
- Load: k6 profiles for the two hot paths — verification clicking (target: 50ms p95 server) and SSE fanout.

## 5.18 Observability

OpenTelemetry traces (API → worker → LLM gateway spans share trace ids with the *product-level* AI trace records — one id from HTTP request to prompt to claim); structured JSON logs (loguru) with project/user/job correlation; Sentry for errors; metrics: queue depths, event lag, LLM latency/cost per tier per agent, **verification rejection rate per agent** (the product-quality north-star metric, alarmed at 2× baseline), extraction precision on canary docs. Dashboards: Grafana Cloud free tier initially. Cost observability is product-critical: per-project LLM spend is a first-class column, surfaced to us and (softly) to users.

## 5.19 Scalability

Honest capacity math: 10k active projects × ~50 LLM jobs/project-week ≈ 0.8 jobs/sec peak — trivially queueable; the constraint is provider rate limits and spend, not our infra. Postgres: 10k projects × ~50k rows avg ≈ 5×10⁸ rows worst-case across partitioned tables — partition `events` and `chunks` by project hash range when >10⁸; everything else is fine indefinitely. WebGL graph rendering caps at ~10⁴ nodes/view (we cap server-side anyway). The scaling problems worth designing for now are *organizational* (packs as the extension surface, contracts/ as the frozen interface) rather than load. The first real load problem will be literature-scale corpus features (year 2+) — that's a new service with its own design doc, deliberately out of scope here.
