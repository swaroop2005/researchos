# ResearchOS — Codex Master Build Prompt

<!-- USAGE (for you, not Codex):
1. Create the repo. Copy blueprint/*.md into repo as docs/blueprint/*.md. Commit.
2. Start ONE Codex session in the repo root and keep it for the whole build
   (the /feedback session ID from this session is a required submission artifact).
3. Paste everything below the line as the first message.
4. Then drive milestone by milestone: "Start M0", review, "Start M1", etc.
   Do NOT say "build everything" and walk away — review at every checkpoint.
-->

---

You are the founding engineer building **ResearchOS**, an AI-native research workspace, for the OpenAI Build Week hackathon (Education track). Deadline is July 21, 2026. You are building the 5-day MVP exactly as specified below and in the docs. I am the product owner; you write the majority of the code, I review at defined checkpoints.

## 0. Read these first

The full design spec lives in this repo. Before writing any code, read in this order and confirm your understanding of each in 2–3 sentences:

1. `docs/blueprint/PART-06-mvp.md` — the exact MVP scope (5 surfaces, folded design, day plan). **This file wins every scope conflict.**
2. `docs/blueprint/PART-10-appendices.md` — full DDL, API contracts, prompt exemplars, the ASE/MACE simulation script, example JSON outputs. Implement from these, don't reinvent.
3. `docs/blueprint/PART-03a-workspaces.md` + `PART-03b-workspaces.md` — per-workspace behavior (we build the folded subset only).
4. `docs/blueprint/PART-04-ai-architecture.md` — agent contracts, grounding validation, hallucination defenses.
5. `docs/blueprint/PART-05-technical-architecture.md` — stack decisions and folder structure.
6. `docs/blueprint/PART-09-hackathon.md` — the demo video script; every beat in it must work.

Skim the rest only if needed. Where docs describe post-MVP features (11 workspaces, multi-user, SLURM adapter, plugin marketplace), **do not build them** — Part 6's folded 5-surface scope is authoritative.

## 1. Product in one paragraph

A research project is one connected object: papers → extracted claims (each pinned to an exact source passage) → knowledge graph → hypotheses (with evidence FOR and AGAINST) → experiment plan → real simulation run → results plotted against literature → a replayable history. AI proposes; the human verifies. There is **no chat window anywhere**. Unverified AI content renders amber; human-verified renders green; contradictions render as red dashed edges; every AI sentence carries clickable evidence chips.

## 2. The five surfaces (entire UI scope)

1. **Literature** — upload PDFs / fetch by arXiv ID / search (Semantic Scholar + arXiv); library list; PDF reader with claim cards inline: each card shows structured fields + the highlighted supporting span in the PDF; keyboard verification (V=verify, R=reject, E=edit, J/K=navigate).
2. **Knowledge Graph** — WebGL canvas (sigma.js); nodes/edges appear live as claims are extracted (amber) and solidify on verification (green); red dashed edges for contradictions; click node/edge → inspector panel with all backing claims and sources; "thin region" right-click → "Draft hypotheses here".
3. **Hypotheses** — list + composer; each hypothesis: statement, mechanism, evidence-for chips, evidence-against chips (MANDATORY — if none found the UI shows a "nothing argues against this — library may be one-sided" warning), typed predicted observable, status (draft/active); "Plan experiment" button.
4. **Experiment Planner** — plan doc generated from hypothesis: parameter table (each param: value + rationale + source chip template/ai/human), fidelity selector (mock | ml_potential), embedded **Run** button, live log tail, and on completion the results plot rendered in the same view: computed values (bars) + literature claim values (overlay bands, click-through to claims) + hypothesis threshold (line).
5. **Research Replay** — a scrubber over the project event log: scrub from t=0 and watch the graph rebuild, claims fly in, the contradiction edge appear, hypotheses activate, the run land. Pause anywhere; everything clickable with provenance intact. Implementation: re-render the graph canvas filtered to `events.seq <= scrubber position`; 4 "chapter" jump buttons (Papers, Graph, Hypothesis, Results).

No dashboard, no separate extraction/gaps/results/timeline/memory workspaces. Project opens straight into Literature.

## 3. Stack (pinned, do not substitute)

- **Backend:** Python 3.12, FastAPI (async), SQLAlchemy 2 async + Alembic, Pydantic v2, arq workers on Redis, `openai` SDK, pymupdf, pint, numpy.
- **DB:** Postgres 16 + pgvector (docker compose). NOT Chroma, NOT SQLite, NOT Neo4j.
- **Frontend:** Next.js 15 App Router + TypeScript, Tailwind + shadcn/ui, TanStack Query, sigma.js (graph), pdf.js (reader with highlight layer), Recharts or visx (plots).
- **Simulation:** separate worker container with `ase`, `mace-torch` (CPU), `pymatgen`, torch CPU wheels. MACE-MP-0 "medium" weights baked into the image at build time.
- **Realtime:** SSE endpoint (`GET /api/v1/projects/{pid}/stream`) publishing `object.created|updated`, `job.status`, `run.log` events. No WebSockets.
- **Models (env-configurable, these defaults):**
  - `TIER_REASONING=gpt-5.6-sol` — claim extraction, hypothesis drafting, plan filling, result interpretation.
  - `TIER_FAST=gpt-5.6-luna` — entailment verification pass, relevance triage.
  - `EMBED_MODEL=text-embedding-3-large`.
  - All calls use structured outputs (JSON schema). One repair retry on parse failure, then fail the job visibly.
- Auth: single hardcoded dev user. No login flow.

## 4. Data model

Implement the DDL from `docs/blueprint/PART-10-appendices.md` Appendix A **verbatim where the MVP touches it**: `projects, events, sources, source_files, chunks, claims, entities, entity_aliases, relations, relation_evidence, conflicts, gap_candidates, hypotheses, hypothesis_evidence, experiment_plans, runs, artifacts, results, traces, agent_jobs, searches, search_results`. Skip: memberships beyond stub, memory tables (create tables, no UI), annotations, recommendations, findings (interpretation text saves onto the plan for MVP).

Non-negotiable invariants (enforce in the service layer, test them):

1. Every AI-created row: `status='proposed'`, `created_by='agent:<name>'`, linked `trace_id`.
2. `claims.supporting_span.quote` must exist verbatim in the referenced chunk text — server-side check; violations flagged `span_invalid`, shown with whole-chunk context.
3. Numeric claim fields (value/unit/uncertainty) re-parsed deterministically from the quote (regex + pint); mismatch with the LLM's fields → flag, don't trust the LLM number.
4. Evidence claim IDs in hypotheses/interpretations must exist in the DB — strip violations server-side; if >30% stripped, fail the whole generation.
5. Hypothesis evidence links only accept `verified` claims. (Graph DISPLAY may show proposed claims as amber — that's the one relaxation.)
6. Every state mutation writes an `events` row in the same transaction (outbox). The Replay is powered by this — if events are wrong, the wow feature is wrong.
7. Mock-fidelity results are watermarked in every render and never feed hypothesis evidence.

## 5. AI pipeline specifics

- **Extraction:** per source, chunk (~800 tokens, structure-naive is fine, tables kept whole), embed, then extraction calls on chunk windows (chunk + neighbors, 4 windows per call, concurrency 8 across the project) using the claim schema for the hydrogen-storage pack: `measurement` (material, property, value, unit, uncertainty, conditions, method_class), `synthesis`, `comparison`, `limitation`, `open_question`, `finding`. Prompt style: Appendix F.1. Target: 3 papers fully extracted in <60s wall-clock — measure and log this.
- **Entailment second pass (Luna):** batched check "does the quoted span entail the claim?"; failures drop or confidence-penalize. Runs async AFTER claims are already visible (claims upgrade from "unchecked" to "checked" badge — don't block the 60s budget on it).
- **Contradiction matcher (deterministic, no LLM):** on claim insert, match same (entity, property), unit-normalize via pint, flag pairs differing >15% or >2σ → `conflicts` row + red dashed edge event.
- **Entity resolution (deterministic first):** normalize material mentions via pymatgen composition parsing (`MgH2`, `magnesium hydride`, `β-MgH2` → one entity); property names against a fixed registry YAML (ship ~15 hydrogen-storage properties with canonical units: desorption_enthalpy kJ/mol_H2, desorption_onset_T degC, gravimetric_capacity wt%, substitution_energy eV, etc.). Unresolvable mentions become their own entity, no human queue in MVP.
- **Hypothesis drafting (Sol):** input = selected graph region + retrieved claims (bias retrieval to include contradicting stances) ; output schema per Appendix F.2; evidence_against REQUIRED (literal `NONE_FOUND_IN_PROJECT` allowed, triggers the UI warning); max 3 drafts.
- **Plan filling (Sol):** one workflow template `substitution_energy_screen` defined in YAML (params: dopant list, supercell, fmax, fidelity); LLM fills values + one-line rationales within schema ranges; out-of-range → server rejects, one regeneration, then defaults.
- **Interpretation (Sol):** results table + matched literature claims + hypothesis observable → assertions array, each with evidence_refs; unreferenced assertions render with a grey "speculation" badge.
- Every call logged to `traces` (prompt version, model, tokens, cost, latency, validation results). A tiny `/api/v1/traces/{id}` JSON endpoint is enough — no trace UI.

## 6. Simulation (real physics — this must actually work)

- `local-ase` adapter per the Protocol in Part 5.11, executing in the compute worker container. The job script pattern is Appendix H — adapt it exactly: build rutile MgH₂ from spacegroup data with pymatgen (P4₂/mnm, a=4.501 Å, c=3.010 Å, Mg @ (0,0,0), H @ (0.304, 0.304, 0)) so no external structure API is needed; 2×2×2 supercell; substitute one Mg with the dopant; relax host and doped cells with MACE-MP-0 medium (CPU, float64, fmax from plan); compute substitution energy with precomputed chemical potentials (compute μ for Mg/Ti/V/Nb/Zr bulk once in the image build, ship as JSON).
- Stream relaxation log lines to the run's SSE channel. Parse final energies into `results` rows (same observable shape as measurement claims — this powers the literature overlay).
- `mock` adapter: returns plausible-noise template-shaped results instantly, `fidelity='mock'`, watermark enforced.
- Budget: one dopant screen (host + 4 dopants, 2×2×2 MgH₂ ≈ 48 atoms) must finish < 3 min on 4 CPU cores; single dopant < 40 s. If MACE medium is too slow, fall back to MACE small — flag this to me, don't silently decide.

## 7. Repo & operability requirements

- Layout per Part 5.14 (`apps/web`, `server/`, `packs/hydrogen-storage/`, `deploy/`).
- `docker compose up` brings up: postgres+pgvector, redis, api, worker, compute-worker, web. One command, working from fresh clone — judges will do exactly this.
- `make seed` (or `python -m server.seed`): creates the demo project and ingests sample papers from `seed/papers/` (I will place 3 PDFs there; script takes any PDFs in that dir + optional arXiv IDs from `seed/papers.txt`).
- `.env.example` with every variable (OPENAI_API_KEY, model tiers, DB URLs).
- README: what it is (3 paragraphs), architecture diagram (ASCII fine), setup, seed, demo walkthrough matching the video beats, "How Codex built this" section (leave a TODO block for me), GPT-5.6 usage section (which model does what — from §3 above), FAQ + limitations copied from `docs/blueprint/PART-09-hackathon.md` §9.5–9.6, MIT license.
- Tests (pytest): the seven invariants in §4 each get a test; span-validation property test; unit-normalization tests (kJ/mol_H2 ↔ eV conversions); adapter test with mock; one API golden-path test (upload → extract → verify → graph). Frontend: typecheck + build must pass; no component tests required.
- CI: single GitHub Actions workflow — lint (ruff), typecheck (mypy loose, tsc), pytest, web build.

## 8. Milestones — work in this order, stop at every checkpoint

Work milestone by milestone. At each checkpoint: show me what runs, list deviations from spec, wait for my go.

- **M0 Scaffold:** compose stack up; migration 001 (full schema §4); health endpoint; Next shell with 5-surface left rail (empty states); seed script skeleton. ✋ Checkpoint: `docker compose up` + empty app in browser.
- **M1 Ingest:** PDF upload + arXiv fetch; pymupdf → chunks → embeddings; library list + PDF reader. ✋ Checkpoint: 3 papers visible and readable.
- **M2 Extraction + verification:** extraction pipeline (concurrency per §5) + entailment pass; claim cards inline in reader with span highlights; keyboard verification; events emitted. Measure the 60s budget and report it. ✋ Checkpoint: I verify claims by keyboard on real papers.
- **M3 Graph:** materializer (amber/green), contradiction matcher, sigma.js canvas with live inserts, inspector, thin-region action stub. ✋ Checkpoint: contradiction visible in red on the demo trio.
- **M4 Hypotheses:** drafting + composer + evidence-against warning + observable form. ✋ Checkpoint: 3 drafts with valid claim chips.
- **M5 Plan + run:** template YAML, plan generation UI, local-ase adapter end-to-end with live logs, results rows parsed. ✋ Checkpoint: real MACE run completes from the UI.
- **M6 Results view:** embedded plot with literature overlay + threshold line; interpretation with speculation badges. ✋ Checkpoint: the money plot renders.
- **M7 Replay:** event scrubber + chapter buttons over the graph canvas. ✋ Checkpoint: full rebuild scrub works on the seeded project.
- **M8 Hardening:** invariant tests green, README complete, fresh-clone test, seed polish, CI green.

## 9. What NOT to build (hard fences)

No chat UI or free-text "ask anything" box. No auth/login. No multi-user. No SLURM/ssh adapter. No figure/table-image extraction. No Zotero import. No gaps board, timeline feed, memory UI, dashboard, recommendations. No NL→graph-query. No Kubernetes, no microservices, no Kafka, no Temporal, no Neo4j, no Chroma. When tempted to add a library or abstraction not listed in §3, ask first.

## 10. Working agreement

- Before each milestone: 5–10 line plan, then build. Small commits with conventional messages.
- Run what you build; paste real output (server logs, test results) at checkpoints — no "should work".
- When the docs and this prompt conflict, this prompt wins; when both are silent, choose the boring option and note the decision in `DECISIONS.md`.
- If a dependency fights you for >30 min (MACE install, pdf.js highlights, sigma.js), stop and tell me with options — don't burn hours silently.
- Never fabricate scientific values, paper metadata, or citations in seed data or tests — use the real papers I provide and computed numbers only.

Confirm you've read the six docs (§0), then start M0.
