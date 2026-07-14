# PART 10 — Appendices (Engineering Reference)

## A. Database schema (DDL, PostgreSQL 16)

Conventions: UUIDv7 PKs (`id uuid primary key default uuid_generate_v7()` — extension shim until PG18), `timestamptz` everywhere, every project-scoped table has `project_id` + composite index, `created_by text` formatted `user:<uuid>` or `agent:<name>`, `ext jsonb not null default '{}'` for domain-pack fields. Enums shown as CHECKs for migration friendliness.

```sql
create table users (
  id uuid primary key, email citext unique not null,
  name text, prefs jsonb not null default '{}', created_at timestamptz not null default now());

create table projects (
  id uuid primary key, name text not null, research_question text,
  domain_pack text not null,            -- 'hydrogen-storage@1.x'
  settings jsonb not null default '{}', created_at timestamptz not null default now());

create table memberships (
  project_id uuid references projects, user_id uuid references users,
  role text not null check (role in ('owner','editor','viewer','advisor')),
  primary key (project_id, user_id));

create table events (                    -- append-only; the outbox & the timeline
  id uuid primary key, project_id uuid not null references projects,
  seq bigint generated always as identity,
  type text not null,                    -- 'claim.verified', 'run.completed', ...
  actor text not null,                   -- user:<id> | agent:<name> | system
  object_type text, object_id uuid, payload jsonb not null default '{}',
  created_at timestamptz not null default now(),
  published_at timestamptz);             -- outbox relay watermark
create index on events (project_id, seq);

create table sources (
  id uuid primary key, project_id uuid not null references projects,
  kind text not null check (kind in ('paper','dataset','patent','webpage','note')),
  title text not null, authors jsonb, year int, venue text, abstract text,
  external_ids jsonb not null default '{}',   -- {doi, arxiv, s2, openalex}
  pdf_status text not null default 'none'
    check (pdf_status in ('none','pending','ready','failed','paywalled')),
  triage text check (triage in ('include','maybe','exclude')),
  retracted bool not null default false,
  created_by text not null, created_at timestamptz not null default now());
create unique index on sources (project_id, (external_ids->>'doi')) where external_ids ? 'doi';

create table source_files (
  id uuid primary key, source_id uuid not null references sources,
  sha256 text not null, mime text, bytes bigint, storage_key text not null);

create table chunks (
  id uuid primary key, project_id uuid not null, source_id uuid not null references sources,
  ordinal int not null, section text, text text not null,
  char_start int, char_end int, is_table bool not null default false,
  embedding vector(1024), tsv tsvector generated always as
    (to_tsvector('english', text)) stored);
create index on chunks using hnsw (embedding vector_cosine_ops);
create index on chunks using gin (tsv);

create table claims (
  id uuid primary key, project_id uuid not null, source_id uuid not null references sources,
  chunk_id uuid references chunks, claim_type text not null,   -- pack-defined
  text text not null,                    -- human-readable statement
  fields jsonb not null default '{}',    -- typed per claim_type schema
  supporting_span jsonb,                 -- {chunk_id, start, end, quote}
  confidence real, status text not null default 'proposed'
    check (status in ('proposed','verified','rejected','flagged')),
  extracted_form jsonb,                  -- original AI output if human-edited
  trace_id uuid, created_by text not null,
  verified_by uuid references users, verified_at timestamptz,
  created_at timestamptz not null default now());
create index on claims (project_id, status);

create table entities (
  id uuid primary key, project_id uuid not null,
  entity_type text not null,             -- Material|Method|Property|Condition|Concept (+pack subtypes)
  canonical_name text not null, ext jsonb not null default '{}',  -- {formula, mp_id, ...}
  created_by text not null, merged_into uuid references entities,
  created_at timestamptz not null default now());
create table entity_aliases (entity_id uuid references entities, alias text,
  primary key (entity_id, alias));

create table relations (
  id uuid primary key, project_id uuid not null,
  src uuid not null references entities, dst uuid not null references entities,
  predicate text not null,               -- has_property|doped_with|synthesized_by|...
  qualifiers jsonb not null default '{}',-- {value, unit, conditions, method_class}
  evidence_count int not null default 0, conflict bool not null default false,
  asserted_by_user bool not null default false,
  unique (project_id, src, dst, predicate, qualifiers));
create table relation_evidence (relation_id uuid references relations,
  claim_id uuid references claims, primary key (relation_id, claim_id));

create table conflicts (
  id uuid primary key, project_id uuid not null,
  claim_a uuid references claims, claim_b uuid references claims,
  kind text not null, delta jsonb, status text not null default 'open'
    check (status in ('open','resolved','dismissed')));

create table gap_candidates (
  id uuid primary key, project_id uuid not null,
  detector text not null,                -- structural_hole|contradiction|method_gap|stated_oq|llm_synthesis
  statement text not null, elements jsonb not null,  -- [{text, evidence_claim_ids[]}]
  evidence_refs jsonb not null default '[]', score real, basis_event_seq bigint,
  status text not null default 'candidate'
    check (status in ('candidate','confirmed','dismissed')),
  dismiss_reason text, trace_id uuid, created_at timestamptz not null default now());
-- confirmed rows are the "gaps"; one table, status-driven (view: gaps)

create table hypotheses (
  id uuid primary key, project_id uuid not null, gap_id uuid references gap_candidates,
  statement text not null, mechanism text,
  observable jsonb,                      -- {property_id, direction, threshold, unit, conditions, tolerance}
  status text not null default 'draft' check (status in
    ('draft','active','supported','refuted','inconclusive','abandoned')),
  priority jsonb,                        -- {impact:1-5, feasibility:1-5}
  version int not null default 1, trace_id uuid, created_by text not null,
  created_at timestamptz not null default now());
create table hypothesis_evidence (hypothesis_id uuid references hypotheses,
  claim_id uuid references claims, stance text not null check (stance in
  ('supports','contradicts')), primary key (hypothesis_id, claim_id));
create table hypothesis_versions (id uuid primary key, hypothesis_id uuid,
  snapshot jsonb not null, created_at timestamptz not null default now());

create table experiment_plans (
  id uuid primary key, project_id uuid not null, hypothesis_id uuid references hypotheses,
  template_id text not null, fidelity text not null
    check (fidelity in ('mock','ml_potential','dft')),
  parameters jsonb not null,             -- [{name, value, rationale, source:'template|ai|human'}]
  outcome_map jsonb,                     -- [{condition, implication}]
  cost_estimate jsonb, status text not null default 'draft'
    check (status in ('draft','review','approved','frozen','executed')),
  version int not null default 1, created_by text not null,
  created_at timestamptz not null default now());

create table runs (
  id uuid primary key, project_id uuid not null, plan_id uuid references experiment_plans,
  adapter text not null, status text not null default 'queued' check (status in
    ('draft','queued','submitted','running','completed','failed','cancelled')),
  external_ref text, fidelity text not null, params jsonb not null,
  code_versions jsonb,                   -- {ase:'3.23', mace:'0.3.6', pack:'1.0.2'}
  started_at timestamptz, finished_at timestamptz, failure jsonb,
  retry_of uuid references runs, created_by text not null,
  created_at timestamptz not null default now());
create table artifacts (id uuid primary key, run_id uuid references runs,
  role text not null, sha256 text not null, storage_key text not null,
  mime text, bytes bigint);

create table results (                   -- NOTE: same observable shape as measurement claims
  id uuid primary key, project_id uuid not null, run_id uuid references runs,
  entity_id uuid references entities, property_id uuid references entities,
  value double precision, unit text, uncertainty double precision,
  conditions jsonb, fidelity text not null, ext jsonb not null default '{}',
  created_at timestamptz not null default now());

create table findings (
  id uuid primary key, project_id uuid not null, title text, body text not null,
  status text not null default 'draft' check (status in ('draft','saved')),
  trace_id uuid, created_by text not null, created_at timestamptz not null default now());
create table finding_evidence (finding_id uuid references findings,
  ref_type text not null check (ref_type in ('claim','result','run')),
  ref_id uuid not null, primary key (finding_id, ref_type, ref_id));

create table memory_items (
  id uuid primary key, project_id uuid not null,
  category text not null check (category in
    ('decision','insight','failure','dead_end','preference')),
  text text not null, embedding vector(1024),
  provenance jsonb not null default '[]', status text not null default 'proposed'
    check (status in ('proposed','active','deprecated')),
  usage_count int not null default 0, created_by text not null,
  approved_by uuid, created_at timestamptz not null default now());
create table memory_usage_log (memory_id uuid references memory_items,
  trace_id uuid not null, used_at timestamptz not null default now());

create table traces (                    -- every LLM call
  id uuid primary key, project_id uuid, agent text not null, task text not null,
  prompt_version text not null, model text not null, tier text not null,
  context_manifest jsonb not null,       -- component list + hashes + trims
  output jsonb, validation jsonb,        -- grounding-check results
  tokens_in int, tokens_out int, cost_usd numeric(10,5), latency_ms int,
  created_at timestamptz not null default now());

create table agent_jobs (id uuid primary key, project_id uuid not null,
  agent text not null, focus jsonb not null, status text not null default 'queued'
    check (status in ('queued','running','completed','failed','deferred')),
  attempts int not null default 0, trace_id uuid, error text,
  created_at timestamptz not null default now());

create table recommendations (id uuid primary key, project_id uuid not null,
  action text not null, rationale text not null, evidence_refs jsonb,
  basis_event_seq bigint, status text not null default 'fresh',
  created_at timestamptz not null default now());

create table annotations (id uuid primary key, project_id uuid not null,
  kind text not null check (kind in ('decision','meeting','idea','note')),
  body text not null, anchor_event_seq bigint, created_by text not null,
  created_at timestamptz not null default now());

create table searches (id uuid primary key, project_id uuid not null,
  query text not null, sources jsonb not null, status jsonb not null default '{}',
  created_by text not null, created_at timestamptz not null default now());
create table search_results (id uuid primary key, search_id uuid references searches,
  source_api text not null, payload jsonb not null, triage_score real,
  rationale text, dedup_source_id uuid references sources);
```

## B. Entity-relationship diagram (lifecycle spine)

```
users ──< memberships >── projects ──< events (append-only)
                              │
   searches ──< search_results│
                              ▼
   sources ──< source_files   │        the PROVENANCE SPINE
      │                       │   ┌────────────────────────────────┐
      └──< chunks ──< claims ─┼──▶│ chunk → claim → relation →     │
                        │     │   │ gap → hypothesis → plan →      │
        relation_evidence     │   │ run → result → finding →       │
      entities ──< relations ─┤   │ memory_item                    │
      (aliases, merges)       │   │ every arrow = FK, every object │
                              │   │ = status + created_by + trace  │
   gap_candidates ────────────┤   └────────────────────────────────┘
      └── hypotheses ──< hypothesis_evidence (stance ±)
             └── experiment_plans ──< runs ──< artifacts
                                        └──< results ──< finding_evidence >── findings
   memory_items ──< memory_usage_log      traces ◀── every AI-born row
```

## C. API contracts (representative; full OpenAPI generated)

```
POST /api/v1/projects/{pid}/searches
  { "query": "Nb2O5 MgH2 kinetics", "sources": ["s2","arxiv","openalex"] }
  → 202 { "search_id": "…", "stream": "/projects/{pid}/stream?topic=search:…" }

POST /api/v1/projects/{pid}/jobs
  { "agent": "extractor", "focus": {"source_ids": ["…"]} }
  → 202 { "job_id": "…" }

POST /api/v1/projects/{pid}/claims/{cid}/verify
  { "edits": {"fields": {"value": 74.5}}, "note": null }
  → 200 { claim }            # 409 problem+json code=CLAIM_NOT_PROPOSED if raced

POST /api/v1/projects/{pid}/gaps/{gid}/confirm    { "novelty_check_id": "…" | null }
POST /api/v1/projects/{pid}/gaps/{gid}/dismiss    { "reason": "thermodynamically forbidden…" }

POST /api/v1/projects/{pid}/hypotheses/{hid}/status
  { "to": "supported", "proposal_id": "…" }        # human-only principal

POST /api/v1/projects/{pid}/plans/{plid}/execute
  { "adapter": "local-ase" }
  → 202 { "run_ids": ["…"] }

GET  /api/v1/projects/{pid}/graph/neighborhood?entity=E12&hops=2&verified_only=true
  → { "nodes":[…], "edges":[{"id":"R7","predicate":"doped_with",
       "evidence_count":2, "claim_ids":["C118","C119"], "conflict":false}], "truncated":false }

GET  /api/v1/projects/{pid}/stream        (SSE)
  event: object.updated   data: {"type":"claim","id":"…","status":"verified"}
  event: job.status       data: {"job_id":"…","status":"completed","summary":"61 claims"}
  event: run.log          data: {"run_id":"…","lines":["Step 12: E=-142.3 eV …"]}

Errors: RFC7807 { "type":"…", "code":"GROUNDING_VIOLATION", "title":"…",
                  "detail":"…", "trace_id":"…" }
```

## D. Sequence diagram — verify claim → graph → recommendation

```
User        API           Postgres        Relay      Cartographer   Scribe
 │ POST verify │              │              │             │           │
 │────────────▶│ tx: claim→verified          │             │           │
 │             │    + event row (outbox)     │             │           │
 │◀─200 claim──│              │              │             │           │
 │             │              │◀─poll────────│             │           │
 │             │              │  publish claim.verified ──▶│           │
 │             │              │              │  upsert entities/       │
 │             │              │◀─────────────│  relations (+evidence)  │
 │             │              │  event graph.updated ─────────────────▶│
 │             │              │              │             │  (debounced)
 │             │              │◀── write recommendation / memory proposal
 │◀═ SSE: object.updated(claim), object.updated(graph), recommendation.fresh ═│
```

## E. Component diagram (backend modules)

```
routers ─▶ domain services ─▶ [Postgres + outbox]
   │            │  ▲                   │
   │            ▼  │                   ▼ relay
   │      ai/context_builder     Redis Streams ─▶ consumers:
   │            │                     cartographer | scribe | integrity | sse-fanout
   │            ▼
   │      ai/gateway (tiers: reasoning|fast|embed) ─▶ providers (fallback chain)
   │            │            └── traces table (every call)
   ▼            ▼
 packs/loader ──▶ [ontology, claim schemas, templates, parsers⟂sandbox, prompts, evals]
 adapters: mock | local-ase(container) | ssh-slurm(poller)  ← workers/compute
```

## F. Prompt library (two exemplars, abbreviated; full library in `server/ai/prompts/`)

**F.1 `extractor/claims@v3` (reasoning tier)**

```
SYSTEM
You extract structured scientific claims from a provided text chunk. Rules:
1. Use ONLY the provided text. If information is absent, omit the claim.
2. Every claim must include supporting_span: a verbatim quote from the chunk.
3. Never infer numeric values not present; never combine values across sentences
   unless the sentence structure explicitly links them.
4. If a value has no units in the text, set unit=null and add flag "unitless".
5. Prefer fewer, higher-confidence claims.
{domain_pack_addendum: hydrogen-storage@1.0 — claim types, property registry,
 canonical units, 3 few-shot exemplars incl. one "extract nothing" case}

USER
CHUNK (source S-14, "Pinkerton 2005", section: Results, chunk 7/23):
"""{chunk_text}"""
NEIGHBOR CONTEXT (read-only, do not extract from): """{prev} … {next}"""
OUTPUT: JSON array of claims per schema claim_v3. Empty array is a valid answer.
```

**F.2 `hypothesist/draft@v2` (reasoning tier)**

```
SYSTEM
You draft falsifiable scientific hypotheses from a confirmed research gap.
Rules: every evidence_for/against entry must be a claim ID from CONTEXT;
evidence_against is REQUIRED (if none found, return the literal token
"NONE_FOUND_IN_PROJECT"); observable must use the property registry; statement
must be refutable by a feasible measurement — state that measurement in test_sketch.
Do not exceed 4 hypotheses. Do not restate the gap as a hypothesis.

USER
GAP: {gap statement + elements with claim ids}
GRAPH NEIGHBORHOOD: {compact serialization, §4.3 format}
RETRIEVED CLAIMS (incl. contradiction-biased set): {claims with ids}
MEMORY (5 max): {items incl. dead ends}
OUTPUT: JSON per hypothesis_draft_v2.
```

## G. Example outputs

**G.1 Extracted claim (as stored):**

```json
{ "id": "C-112", "claim_type": "measurement", "source_id": "S-14",
  "text": "MgH2 desorption enthalpy is 74.5 kJ/mol H2 measured by DFT-PBE",
  "fields": { "material": {"mention": "MgH2", "entity_id": "E-12"},
    "property": "desorption_enthalpy", "value": 74.5, "unit": "kJ/mol_H2",
    "uncertainty": 1.2, "method_class": "computational:DFT-PBE",
    "conditions": {"pressure": "1 bar", "temperature": null} },
  "supporting_span": { "chunk_id": "CH-231", "start": 412, "end": 508,
    "quote": "the calculated desorption enthalpy of 74.5 ± 1.2 kJ mol−1 H2 at the PBE level" },
  "confidence": 0.93, "status": "verified", "created_by": "agent:extractor",
  "verified_by": "u-marcus", "trace_id": "T-8812" }
```

**G.2 Hypothesis draft (agent output, post-validation):**

```json
{ "statement": "Co-doping MgH2 with Nb2O5 (≤2 wt%) and carbon scaffolding reduces
    desorption onset temperature below 275 °C while retaining ≥90% capacity over
    50 cycles",
  "mechanism": "Nb2O5 provides catalytic H-recombination sites [C-118] while the
    scaffold limits particle sintering implicated in cycling loss [C-201, C-205]",
  "evidence_for": ["C-118", "C-119", "C-201"],
  "evidence_against": ["C-131"],
  "observable": { "property": "desorption_onset_T", "direction": "<",
    "threshold": 275, "unit": "degC", "secondary": {"property":
    "capacity_retention_50cyc", "direction": ">=", "threshold": 0.90} },
  "test_sketch": "TPD measurement post ball-milling synthesis; screening proxy:
    computed H-vacancy formation energy at doped surface vs pristine" }
```

**G.3 Memory items:**

```json
[{ "category": "dead_end",
   "text": "Nb2O5 loadings >5 wt% degrade cycling capacity — do not propose high-loading
     variants. Basis: C-201 (Friedrichs 2006), dismissed gap GC-9.",
   "provenance": [{"type":"claim","id":"C-201"},{"type":"gap","id":"GC-9"}] },
 { "category": "failure",
   "text": "MACE-MP relaxations of Ti-substituted MgH2 2x2x2 cells need fmax=0.01 eV/Å;
     0.05 gave spurious 0.3 eV site-preference inversion (R-33 vs R-35).",
   "provenance": [{"type":"run","id":"R-33"},{"type":"run","id":"R-35"}] }]
```

## H. Simulation example (local-ase adapter, `substitution_energy_screen` step)

```python
# generated job script (pack template + params); runs in sandboxed container
from ase.io import read
from ase.optimize import BFGS
from ase.filters import FrechetCellFilter
from mace.calculators import mace_mp
import json, sys

params = json.load(open("params.json"))       # {dopant:"Ti", supercell:[2,2,2], fmax:0.01}
calc = mace_mp(model="medium", device="cpu", default_dtype="float64")

base = read("MgH2_mp-23710.cif")              # pack-shipped reference structure
cell = base.repeat(params["supercell"])
host = cell.copy()
idx = next(i for i, a in enumerate(cell) if a.symbol == "Mg")
cell[idx].symbol = params["dopant"]

results = {}
for tag, atoms in {"host": host, "doped": cell}.items():
    atoms.calc = calc
    BFGS(FrechetCellFilter(atoms), logfile=sys.stdout).run(
        fmax=params["fmax"], steps=300)
    results[tag] = atoms.get_potential_energy()

# E_sub = E(doped) - E(host) - mu(dopant) + mu(Mg); chemical potentials from
# pack reference table (MACE-MP bulk energies, precomputed)
mu = json.load(open("chem_potentials.json"))
results["substitution_energy_eV"] = (results["doped"] - results["host"]
                                     - mu[params["dopant"]] + mu["Mg"])
json.dump(results, open("out/result.json", "w"))
```

Parsed to a `results` row: `(entity=E-12:MgH2+Ti, property=substitution_energy, value=…, unit=eV, fidelity=ml_potential, run_id=R-41)` — the same shape as a literature measurement claim, hence the overlay plot.

## I. Knowledge-graph example (demo project excerpt)

```
E-12  Material  "MgH2"        {formula: MgH2, mp_id: mp-23710}
E-31  Material  "Ti"          E-44  Material "Nb2O5"      E-51 Concept "carbon scaffold"
P-3   Property  "desorption_enthalpy" (kJ/mol_H2)
P-7   Property  "desorption_onset_T" (degC)     P-9 Property "capacity_retention"

E-12 --has_property--> P-3   :: 74.5±1.2 (DFT-PBE)   [C-112]
E-12 --has_property--> P-3   :: 71.0±2   (calorimetry)[C-131]   [CONFLICT](C-112,C-131: Δ=3.5, methods differ)
E-12 --doped_with--> E-31    :: effect: onset_T −60°C [C-118,C-119]
E-12 --doped_with--> E-44    :: effect: kinetics ↑    [C-118,C-201]
E-44 --has_property--> P-9   :: degrades >5wt%        [C-201]
E-12 + E-44 : P-9  ── NO EDGE ──▶ gap GC-9 basis (structural hole:
     Ti, V, Fe2O3 all have P-9 edges; Nb2O5 does not)
```

## J. Build-order checklist (engineer-facing, MVP week)

```
[ ] D0 compose stack ▸ migration 001 (all tables) ▸ MACE container smoke test (MgH2 relax < 60s)
[ ] D1 outbox+relay ▸ project CRUD ▸ S2+arXiv connectors ▸ search UI+triage ▸ app shell
[ ] D2 ingest(pymupdf→chunks→embeddings) ▸ extractor(+entailment) ▸ verification UI ▸ materializer
[ ] D3 graph API+canvas ▸ detectors(hole,contradiction) ▸ gap board+novelty ▸ hypothesist+composer
[ ] D4 planner(2 templates) ▸ adapters(mock,local-ase) ▸ run monitor+SSE logs ▸ results+overlay plot ▸ analyst
[ ] D5 recommendations ▸ memory proposals ▸ timeline feed ▸ demo seed ▸ 3× dry run
Invariants that must never break: provenance FK chain · propose→verify gates ·
mock watermarking · trace on every AI row
```
