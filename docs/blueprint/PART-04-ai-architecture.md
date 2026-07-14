# PART 4 — AI Architecture

> Owner: Principal AI Researcher + Senior ML Engineer

## 4.1 Architectural stance

Five commitments that shape everything below:

1. **AI as a service layer, not a loop-in-charge.** Agents are *event-triggered, bounded workers* that read project state, produce typed proposals, and stop. There is no free-running planner loop in the product path. Long autonomous chains multiply error rates (a 95%-reliable step chained 10 deep is 60% reliable) and destroy auditability. Bounded agents with human gates between stages keep per-interaction reliability high and blame assignable.
2. **Structured output everywhere.** Every agent's contract is a JSON schema (domain-pack-extended). Prose is a rendering of structure, never the source of truth.
3. **Model-agnostic routing.** All calls go through one internal gateway with named *capability tiers*, not hardcoded models: `tier: reasoning` (frontier model — extraction of complex claims, hypothesis generation, interpretation), `tier: fast` (cheap model — triage, entailment checks, summarization, classification), `tier: embed` (embedding model). Config maps tiers → providers/models; swap without code changes. Budget guardrails per tier per project. *(Build Week pin: both LLM tiers map to GPT-5.6 — event requirement and simplicity; `embed` maps to text-embedding-3-large. The tier abstraction ships anyway; post-hackathon remapping is a config edit.)*
4. **Grounding is enforced by the server, not requested of the model.** Schemas force `evidence_refs[]`; the server validates referenced IDs/spans exist; invalid references are stripped and the output flagged. The model is never *trusted* to ground — it is *checked*.
5. **Every call is a trace.** Inputs (context bundle hash + components), prompt version, model, output, validation results, latency, cost — persisted, linked from every AI-born object ("how was this made?"). Traces are our eval dataset, our debugging surface, and our audit story.

## 4.2 Memory System

Four tiers, distinct in lifetime, store, and write policy:

| Tier | Contents | Store | Write policy | Lifetime |
|---|---|---|---|---|
| **Working** | Current task bundle: the objects an agent is acting on | Assembled per-call (no store) | n/a | One call |
| **Project state** | All typed objects (claims, graph, hypotheses, runs, results) | Postgres (+pgvector) | Propose → human verify | Project |
| **Distilled memory** | MemoryItems: decisions, insights, failures, dead ends, preferences | Postgres + embeddings | Agent-proposed → human-approved (Part 3.11) | Project → lab (y2) |
| **Ambient/user** | Per-user preferences (units, verbosity, notation) | User profile | Explicit or confirmed-inferred | Account |

Key design choices and their reasons:

- **Project state IS the primary memory.** Most "agent memory" systems bolt a vector store of chat snippets onto a stateless app. We invert: the structured record is the memory; embeddings are an index into it, not a parallel truth. There is no "conversation memory" because there is no central conversation.
- **Distillation is human-gated.** An auto-written memory that's wrong silently corrupts every future context. Approval cost is one click; corruption cost is unbounded. (Trade-off accepted: some memories never get approved. Mitigation: inbox nudges, one-click approve.)
- **Forgetting is a feature.** Deprecation + usage-decay review (3.11) because stale memory is worse than no memory — it's confidently outdated context.
- **No cross-project leakage without explicit promotion.** Lab-tier memory (year 2) is an explicit promote action with provenance, not ambient bleed — both for correctness and for the industrial persona's IP walls.

## 4.3 Context Engineering

Every agent call's context is built by one shared **Context Builder** service — the most leverage-dense component in the AI layer. Signature:

```
build_context(task_type, focus_objects[], project_id, budget_tokens) -> ContextBundle
```

Assembly pipeline:

1. **Task frame** (always): task instructions (prompt-library version-pinned), output schema, project research question, domain-pack system preamble.
2. **Focus objects** (always): full serialization of the objects being acted on (the hypothesis being planned for, the chunk being extracted).
3. **Graph neighborhood** (task-dependent): k-hop subgraph around focus entities, serialized in a compact typed text format (below), depth/breadth trimmed to budget.
4. **Retrieved evidence**: hybrid retrieval (BM25 + vector, reciprocal-rank fusion) over claims/chunks, filtered to `verified` by default; task-specific biases (hypothesis drafting retrieves contradicting-stance claims *deliberately*).
5. **Memory injection**: top-k MemoryItems (cap 5) by relevance + category fit; each injected item logged to `memory_usage_log`.
6. **Budget enforcement**: components have priorities (frame > focus > memory > graph > retrieval tail); trimming is structured (drop whole low-rank items, never truncate mid-object); the bundle records what was trimmed (so "why didn't it know X?" is answerable).

Graph serialization format (compact, unambiguous, token-cheap — roughly 40% fewer tokens than JSON for the same content in our early tests; benchmark to be redone properly):

```
ENTITY E12 material "MgH2" aliases:["magnesium hydride","β-MgH2"] mp:mp-23710
REL E12 --has_property--> P3 "desorption_enthalpy" :: 74.5 kJ/mol_H2 ±1.2 (DFT-PBE) [C-112, C-131 CONFLICT]
REL E12 --doped_with--> E31 "Ti" :: effect=kinetics_improved [C-118, C-119]
GAP G4: E12+E44(Nb2O5) cycling_stability :: no claims; 4 analogous dopants measured
```

Anti-patterns we explicitly reject: dumping raw PDFs into context (cost, noise, un-auditable); unbounded conversation history (there is no conversation); "just use long context" (200k of sludge underperforms 8k of structure on extraction-grade tasks, and costs 25× more).

## 4.4 Prompt Engineering

- **Prompt library as code:** versioned files in-repo (`prompts/<agent>/<task>@v3.md`), rendered with typed variables; every trace pins the version. Changing a prompt = PR + eval run (below). No prompts in database, no prompts edited in prod.
- **Standard anatomy:** role frame → task spec → grounding rules (the same three paragraphs everywhere: cite or mark speculation; say "not found" over guessing; never invent identifiers) → domain-pack addendum → output schema → focus content → few-shot exemplars (pack-provided, 2–3, chosen for boundary cases not happy paths).
- **Schema-first decoding:** provider structured-output/tool-call modes; on parse failure: one repair pass (error message + original output → fix), then fail the job visibly. Never silently retry more than once (cost spiral + masks systematic prompt bugs).
- **Eval harness (non-negotiable, week-1 work):** golden sets per task — for the hydrogen-storage pack: 300 hand-labeled claims from 25 papers (extraction P/R), 40 entailment pairs, 15 gap scenarios with expert judgments, 10 hypothesis-drafting cases scored by rubric. CI runs evals on prompt/model changes; regressions block merge. Extraction precision on numeric claims must stay ≥0.95 (Marcus's churn threshold, Part 2.3); recall is negotiable, precision is not.

## 4.5 Knowledge Graph (as an AI substrate)

Part 3.4 covered the product surface; here, the semantics:

- **Ontology:** core upper ontology (Entity, Property, Method, Condition, Concept + relation types `has_property`, `studied_with`, `part_of`, `causes`, `improves`, `contradicts`, `synthesized_by`) is fixed; domain packs *extend* with subtypes (Material ⊂ Entity; `doped_with` ⊂ part_of-like) and canonical registries (properties with units; materials resolvable to Materials Project/ICSD IDs). Packs cannot alter core semantics — this keeps cross-domain code (gap detectors, context builder) working everywhere.
- **Edges are evidence-bearing:** a relation is a *claim aggregate*, carrying evidence count, source diversity, method mix, and conflict status. All AI consumers receive these signals — an edge backed by 6 experimental papers ≠ an edge backed by one abstract-only extraction, and prompts say so.
- **The graph is a projection** (rebuildable from verified claims + human assertions), never edited directly by agents. Agents propose claims; the materializer moves the graph. Single write-path = single place to enforce integrity.

## 4.6 Multi-Agent System & Agent Responsibilities

Seven named agents. "Agent" here means: a triggered worker with (trigger, context recipe, tier, output schema, write target). Not personalities — contracts.

| Agent | Trigger | Tier | Output → write target |
|---|---|---|---|
| **Librarian** | search created; snowball; novelty check | fast | ranked results + rationales → `search_results` |
| **Extractor** | source ready; extract action | reasoning (+fast entailment pass) | claims (proposed) → `claims` |
| **Cartographer** | claim verified (event) | none (deterministic) + fast for entity-resolution suggestions | graph upserts → `entities/relations` |
| **Gap Analyst** | gap-analysis action | deterministic detectors + reasoning synthesis | gap candidates → `gap_candidates` |
| **Hypothesist** | draft-from-gap action | reasoning | hypothesis drafts → `hypotheses(draft)` |
| **Planner** | plan-experiment action | reasoning | plan drafts → `experiment_plans(draft)` |
| **Analyst** | run completed; interpret action | reasoning | interpretation drafts, anomalies → `findings(draft)`, `anomalies` |
| **Scribe** | lifecycle events; weekly cron | fast | memory proposals, period summaries, recommendations → `memory_items(proposed)`, `period_summaries`, `recommendations` |

(Yes, that's eight rows; Cartographer is mostly-not-an-LLM and we count it as infrastructure with an AI assist. Honesty over symmetry.)

## 4.7 Agent Communication

**Agents do not talk to each other.** They communicate *through the project state and the event bus* (blackboard architecture): Extractor writes claims → verification events → Cartographer materializes → graph-changed events → Scribe recommends gap analysis → user triggers → Gap Analyst reads the graph. Every hop passes through typed, persisted, human-visible state.

Why not agent-to-agent messaging (the fashionable choice): (a) un-auditable intermediate reasoning; (b) compounding errors with no human gate; (c) debugging hell (which agent's context was wrong?); (d) it buys nothing here — our stages have natural human checkpoints anyway. The event bus gives us the coordination without the séance.

Mechanics: Postgres-backed outbox → Redis Streams; consumers are idempotent (event ids); dead-letter queue with UI surfacing (failed agent jobs appear on the dashboard as health flags, not silent losses).

## 4.8 Reasoning Flow (worked example)

"Draft hypotheses from confirmed gap G-4 (Nb₂O₅ cycling-stability hole)":

1. User clicks; API creates `agent_job(hypothesist, focus=G-4)`.
2. Context Builder: frame + G-4 (with evidence subgraph) + 2-hop neighborhood of MgH₂/Nb₂O₅ + retrieval "cycling stability degradation mechanisms dopants" biased to include contradicting stances + memory (hit: dead-end item on >5 wt% loading) + pack heuristics (thermodynamic plausibility rules).
3. Reasoning-tier call, schema `hypothesis_draft_v2` (statement, mechanism, evidence_for[claim_ids], evidence_against[claim_ids], observable{property, direction, threshold, conditions}, test_sketch).
4. Server validation: claim IDs exist OK; observable parses against property registry OK; falsifiability lint (fast-tier: "what result refutes this?") OK; dedup vs existing hypotheses OK.
5. Write drafts (status=draft, created_by=agent:hypothesist, trace linked); event; UI card appears; **stop.** Human takes over in the composer.

Elapsed: 20–60s. Human gates before (confirm gap) and after (edit/activate hypothesis). Cost: one reasoning call + two fast calls.

## 4.9 Failure Recovery

Failure taxonomy and response:

| Failure | Detection | Response |
|---|---|---|
| Provider outage/timeouts | Gateway health, circuit breaker | Route to fallback provider for the tier; else job → `deferred`, user sees "AI busy — manual path available"; auto-retry with backoff |
| Schema parse failure | Validator | One repair pass → fail job visibly with trace link |
| Grounding violation (bad IDs, invalid spans) | Server checks | Strip + flag; if >30% of output stripped, fail the whole job (systematic problem, don't ship the remnant) |
| Quality collapse (model update regression) | Canary evals daily; verification-rejection-rate monitor per agent | Alert; pin previous model; the rejection-rate monitor is the production early-warning: if users start rejecting >2× baseline of an agent's proposals, page us |
| Cost runaway | Per-project/tier budget counters | Soft cap warns, hard cap defers non-interactive jobs |
| Poisoned memory / bad verified claim downstream | Integrity watcher (referential health checks on events) | Flags on dependent objects; blast-radius view (memory usage log; claim → hypotheses/gaps affected) |

Principle: **fail loudly into the manual path.** Every AI feature's failure state is a working non-AI workflow plus an honest error, never a spinner of lies.

## 4.10 Human Approval Points (the gate map)

| Boundary | What's gated | Bypass? |
|---|---|---|
| Claim → verified | Every extracted claim | Sampling-based bulk verify (logged, Part 3.3) |
| Gap candidate → confirmed | Every gap | No |
| Hypothesis draft → active | Every hypothesis | No |
| Plan → execution | Every run batch | Policy toggle can *add* advisor approval; never remove self-approval |
| Result → hypothesis status change | Every status flip | No |
| Memory proposal → active | Every memory item | No |
| Anything → export/publication surface | Provenance completeness check | Warning-level only (user owns their exports) |

The gates are the product's spine. Investor/judge question "why not automate more?" gets the same answer every time: each gate is where error compounds die and where the scientist's ownership of the record is established. Automation *below* the gates (drafting, ranking, checking) increases forever; the gates themselves are load-bearing for trust, pedagogy, and publishability.

## 4.11 Hallucination Prevention (defense in depth)

Layered, in order of leverage:

1. **Task design:** agents transform *provided* evidence; they are never asked open-book knowledge questions. The retrieval scope is the answer scope, and the UI shows the scope.
2. **Schema-forced citation:** every assertive field requires evidence refs; server-verified (IDs exist, spans match verbatim, quotes found in source).
3. **Two-pass extraction:** generate → independent entailment check (different prompt, fast tier) → drop/penalize non-entailed claims. Cuts extraction hallucination substantially at ~15% cost overhead (numbers to be validated on our golden set — treat as hypothesis until eval'd).
4. **Deterministic re-parse of numerics:** values/units/uncertainties re-parsed from the quoted span by code; LLM-field vs parse mismatch → flag. The model never gets to be the last word on a number.
5. **Identifier whitelists:** DOIs, materials IDs, claim IDs must resolve against known registries; unresolvable identifiers are stripped (kills the fake-citation failure class at the API boundary).
6. **Speculation quarantine:** unsourced output isn't deleted — it renders in a visually distinct speculation style, unpromotable to the record. (Sometimes the model's unsourced instinct is a useful lead; it just can't masquerade as knowledge.)
7. **Human verification gates** (4.10) as the final backstop, with the rejection-rate monitor closing the loop back to model/prompt quality.
8. **Eval-gated releases** (4.4): no prompt/model change ships past a regression.

What we deliberately do NOT rely on: "the model seems confident," self-reported confidence scores as truth (we use them only for queue ordering), and RLHF-style politeness as a proxy for accuracy.

## 4.12 Open problems we're honest about

- **Extraction recall ceiling:** we'll miss claims (esp. figure-borne data — excluded in MVP). Position: high-precision partial knowledge beats low-precision complete sludge; recall grows via figure digitization roadmap.
- **Entity resolution at scale** is unsolved in general; we lean on domain registries (materials are unusually blessed here) and human queues. Bio (year 3) will be much harder.
- **Gap quality is unproven.** Structural-hole detection is solid math on top of possibly-biased libraries (your graph only knows what you imported). The novelty spot-check and human gate are mitigations, not solutions. We will measure: % of confirmed gaps that survive 90 days without dismissal.
- **Pedagogy vs. crutch:** does scaffolding teach process or replace it? We commit to a study design (with an education-school partner) comparing research-process rubric scores of scaffolded vs. control student cohorts — because if the answer is "crutch," our education positioning is marketing, and we'd rather know.
