# PART 3 — Workspaces (Complete Specification)

> Owner: Principal Software Architect + Senior Product Designer

## 3.0 The unifying object model (read this before any workspace)

The single most important architectural decision in this document: **every workspace is a view over one shared project graph, not a separate module with its own data.** This is how we avoid rebuilding the fragmentation problem inside our own app.

The core object types (full schema in Part 10):

```
Project
 ├── Source        (paper, dataset, patent, webpage, note)
 │    └── Chunk    (addressable span of a source; unit of provenance)
 ├── Claim         (typed statement extracted from chunks; status: proposed → verified/rejected)
 ├── Entity        (node: material, method, property, condition, concept — typed by domain pack)
 ├── Relation      (edge between entities, backed by ≥1 claim)
 ├── Gap           (structured absence/contradiction; status: candidate → confirmed/dismissed)
 ├── Hypothesis    (falsifiable statement + evidence links + predicted observable)
 ├── Experiment    (plan: protocol, parameters, expected outcomes, cost estimate)
 │    └── Run      (one execution: adapter, inputs, status, artifacts)
 ├── Result        (parsed observable from a run OR imported measurement)
 ├── MemoryItem    (distilled durable knowledge: decision, insight, failure, preference)
 └── Event         (append-only log: who/what/when for every mutation — the timeline IS this log)
```

Every AI-created object is born with `status=proposed` and `created_by=agent:<name>`; promotion to `verified` requires a human action. Every object carries `provenance[]` — a list of (source_id, chunk_id) or (run_id, artifact_id) references. **An object with an empty provenance list renders with a speculation badge in every workspace, no exceptions.**

Workspace = (a subset of object types) + (a layout optimized for one stage's verbs) + (stage-specific AI actions). Deleting all workspaces and rebuilding them from the object model must always be possible — that's the test that logic lives in the right layer.

---

## 3.1 Project Dashboard

### Purpose
The project's home: answers "where am I, what changed, what's next" in under five seconds. This is the anti-fragmentation promise made visible — one screen that proves the whole project lives here.

### User stories
- As Marcus, returning after two weeks of teaching duty, I see what state every stage is in and what I was doing last, so I can resume in minutes instead of an afternoon.
- As Ananya, I see the research lifecycle as a visible pipeline with my current stage highlighted, so I always know what comes next and why.
- As Prof. Chen, I open a student's project and get an honest status picture without interrogating the student.
- As any user, I see AI-proposed next actions ranked, each with a one-line rationale, and can trigger them in one click.

### Features
1. **Lifecycle pipeline strip** — the ten stages as a horizontal stepper; each shows object counts and freshness (e.g., "Literature: 48 sources, 12 unverified extractions, updated 2d ago"). Click → workspace.
2. **Resume card** — last 5 events involving this user + "you were verifying claims from Pinkerton 2005" deep link.
3. **Next-step recommendations** — up to 3 cards from the Recommendation engine (Part 4), each: action, rationale, provenance, one-click execute (which always lands in a review state, never auto-commits).
4. **Project health flags** — heuristic warnings: "3 hypotheses have no linked evidence against them (confirmation-bias check)", "8 runs finished but results unreviewed", "literature snapshot is 60+ days old in a fast-moving area."
5. **Activity feed** — filtered event log (human + agent actions distinguished by icon).
6. **Stats row** — sources, verified claims, graph nodes/edges, open gaps, active hypotheses, runs by status.

### Wireframe description
Three-column layout on desktop. Full-width lifecycle strip at top (72px tall). Left column (60%): resume card, then recommendation cards, then activity feed. Right column (40%): health flags, stats row as compact tiles, mini graph thumbnail (static render, click → Graph workspace). Global left nav rail (icons for all workspaces) persists across the app; top bar holds project switcher, search (⌘K), user menu.

### User flow
Login → last project's dashboard. New project → creation modal (name, domain pack, research question free-text, optional template) → dashboard in empty state with a guided "start with literature search" primary CTA. Returning user: dashboard → resume card → deep link into mid-task state.

### Backend logic
- `GET /projects/{id}/dashboard` aggregates: counts by object type/status (single grouped query over the objects tables), latest N events, cached recommendation set, health flags.
- Health flags computed by a rule engine (pure functions over counts + timestamps), run on a 5-minute debounce after any mutation, cached in Redis. Rules are domain-pack-extensible.
- Recommendations are precomputed asynchronously (event-triggered agent, Part 4.6) and stored; the dashboard never blocks on an LLM call. If none are fresh, the card shows "analyzing recent activity…" with the previous set greyed.

### Frontend components
`LifecycleStrip`, `StageChip`, `ResumeCard`, `RecommendationCard` (shared with Recommendation surfaces elsewhere), `HealthFlag`, `ActivityFeed` + `EventRow`, `StatTile`, `GraphThumbnail`. All read from a normalized client cache (TanStack Query) keyed by object type; server-sent events invalidate keys.

### AI integration
Dashboard itself calls no LLM synchronously. It *displays* outputs of the Scribe (activity summarization: "this week: 14 claims verified, 2 runs failed on convergence") and the Recommender. Both are background agents writing to normal tables.

### Edge cases
- Empty project → guided empty state, not a dashboard of zeros.
- 10k+ events → feed paginates; summarization runs on windows.
- Stale recommendations after big project changes → recommendations carry a `basis_event_id`; if >50 events have occurred since, badge as "possibly stale."
- Agent-flood: a misbehaving agent generating events must not bury human activity → feed defaults to "important" filter (human actions + agent proposals + failures).

### Database tables
`projects`, `events`, `recommendations`, `health_flags` (materialized), plus read-only aggregates over `sources`, `claims`, `hypotheses`, `runs`.

### Future improvements
Cross-project dashboard (P3's group view), weekly email digest, "project pulse" trend sparklines, configurable dashboard blocks (plugin-provided tiles).

---

## 3.2 Literature Workspace

### Purpose
Find, triage, and organize sources from multiple scholarly APIs into a project library — with AI ranking and dedup — such that everything downstream has raw material. This is the acquisition wedge: the first workspace users touch, and the one that must deliver value in the first session.

### User stories
- As Marcus, I run one search that fans out to Semantic Scholar, arXiv, OpenAlex, and Crossref, and get a deduplicated, relevance-ranked list scored against *my project's research question*, not just keyword match.
- As Ananya, I see for each paper an AI triage card — one-sentence relevance rationale, study type, key claim preview — so I can triage 100 papers in an hour without reading them.
- As Marcus, I import my existing Zotero library / BibTeX file and it lands as sources with PDFs attached where available.
- As any user, I mark papers include/maybe/exclude with keyboard shortcuts (J/K to move, 1/2/3 to rate), and my triage decisions are recorded with timestamps (this *is* a PRISMA-style screening log, exportable).
- As Ananya, I click "why is this relevant?" and get the rationale grounded in quoted abstract spans — teaching me what relevance judgment looks like.

### Features
1. **Federated search:** query fans out to Semantic Scholar Graph API, OpenAlex, arXiv, Crossref (parallel, 10s budget, partial results shown as they arrive). Domain pack adds sources (e.g., PubMed for bio; patents for industry tier).
2. **Dedup & merge:** DOI/arXiv-ID exact match, then fuzzy title+authors (normalized Levenshtein > 0.92) → single source record with `external_ids{}` map.
3. **AI triage ranking:** each candidate scored by cheap-model batch call against project question + current graph summary → relevance 0–100, rationale sentence, tags. Batched 20/call; results stream in.
4. **Query expansion:** AI proposes 3–5 additional queries (synonyms, adjacent methods, key-author sweeps) shown as chips — user clicks to run, never auto-run (cost + control).
5. **PDF acquisition:** Unpaywall lookup for OA copies; arXiv direct; user upload; institutional proxy link-out (we never pirate — this is a hard legal fence; see edge cases).
6. **Library table:** virtualized list, saved filters, columns (year, venue, citations, triage status, extraction status), full-text search over acquired PDFs.
7. **Citation snowballing:** from any included paper: "search its references / its citers" (Semantic Scholar citation graph) — the highest-precision discovery move real researchers use.
8. **Reader pane:** PDF viewer with extraction highlights overlaid (chunks that produced claims are tinted; click → claim).

### Wireframe description
Two modes. **Search mode:** top search bar with source-selector chips; below, result cards (title, authors, year, venue, citation count, triage score badge, rationale line, include/maybe/exclude buttons) in a single scrollable column; right rail shows query-expansion chips and running source-status (SS done:214 - arXiv done:89 - OpenAlex loading). **Library mode:** table view left (60%), reader pane right (40%) opens on row click. Mode toggle top-left. Bulk-select toolbar appears on multi-select.

### User flow
Dashboard CTA → search mode pre-filled with project question → user edits query → results stream → user triages with keyboard → included papers enter library with `pdf_status=pending` → background PDF acquisition + parsing → papers ready for extraction (badge appears) → user proceeds to Extraction (prompted after ≥5 sources ready).

### Backend logic
- `POST /projects/{id}/searches` → creates `search` record, enqueues per-source fetch jobs (queue: `io`), each writes `search_results`; SSE channel streams arrivals.
- Rate-limit governor per external API (token bucket in Redis; Semantic Scholar 1 rps unauthenticated — get the API key day one).
- Source ingestion pipeline (queue: `cpu`): PDF fetch → text extraction (GROBID container for structure: title/sections/references; fallback pymupdf) → chunking (structure-aware: by section, ~800 tokens, 100 overlap; tables kept atomic) → embeddings (per chunk) → `chunks` rows + pgvector index.
- Triage scoring job (queue: `llm`): batches of 20 abstracts + project context → structured output array; retries with smaller batches on parse failure.

### Frontend components
`SearchBar`, `SourceSelectorChips`, `ResultCard`, `TriageButtons` (keyboard-bound), `QueryExpansionChips`, `LibraryTable` (TanStack Table + virtualizer), `PdfReader` (pdf.js wrapper with highlight layer), `IngestionStatusBadge`, `SnowballMenu`.

### AI integration
- Triage ranking (cheap model, batched, structured output).
- Query expansion (one call per search, cached by query hash).
- "Why relevant" on-demand explanations (grounded: must quote abstract spans; renders quotes as highlighted).
- No extraction here — that's the next workspace; keeping stages distinct keeps verification meaningful.

### Edge cases
- External API down → partial results with per-source error chips; search is re-runnable per-source.
- Paywalled PDF → source exists with metadata + abstract only; extraction runs abstract-only with a visible "abstract-only" limitation badge on all derived claims.
- Duplicate import (Zotero + search overlap) → merge by external ID, union metadata, keep earliest triage decision.
- Non-English papers → detect language; triage still works (models are multilingual) but flag it.
- Scanned/image PDFs → OCR fallback (tesseract) with quality flag; low-quality text blocks extraction with explanation rather than producing garbage claims.
- Legal fence: no Sci-Hub, no publisher scraping. Institutional access via link-out only. This will frustrate users; the honest answer is a roadmap item for publisher partnerships and a "request from author" mailto helper.
- Search returning 5,000 results → hard cap at 500 fetched per source with "refine query" prompt; triage the top-ranked 200.

### Database tables
`searches`, `search_results`, `sources`, `source_files`, `chunks` (with `embedding vector`), `triage_decisions`, `ingestion_jobs`.

### Future improvements
Alert subscriptions ("new papers matching this project weekly" — retention gold), patent sources, Zotero live-sync (two-way), PRISMA flow-diagram export for systematic reviews, publisher OA partnerships, reference-manager-grade citation styling.

---

## 3.3 Extraction & Knowledge Workspace

### Purpose
Turn included sources into **typed, verifiable claims** — the atomic units everything downstream consumes. This workspace is the quality gate of the entire product: if extraction precision fails, the graph, gaps, and hypotheses are built on sand. Accordingly it gets the most careful human-in-the-loop UX in the app.

### User stories
- As Marcus, I select 10 ready papers and hit "extract"; minutes later I have a verification queue of claim cards, each showing the claim, its type, and the exact source passage highlighted — I verify or reject each in ~5 seconds.
- As Marcus, when a claim says "MgH₂ desorption enthalpy = 74.5 kJ/mol H₂ (DFT-PBE)", the value, units, material, property, method, and conditions are separate structured fields I can correct inline.
- As Ananya, claims I verify visibly flow into the knowledge graph, so I *see* my reading accumulate — the motivational loop.
- As Prof. Chen, I can audit any claim to its passage in two clicks, forever.
- As Marcus, contradictory claims from different papers (same material+property, incompatible values) are auto-flagged into a "conflicts" queue rather than silently coexisting.

### Features
1. **Extraction runs:** per-source pipeline producing claims of types from the domain pack ontology. Hydrogen-storage pack claim types: `measurement` (material, property, value, unit, uncertainty, conditions, method), `synthesis` (material, route, precursors, conditions), `comparison`, `mechanism`, `limitation`, `dataset_pointer`. Core (domain-agnostic) types: `finding`, `method_description`, `open_question`, `definition`.
2. **Verification queue:** card stack UI; each card = claim fields + source snippet with the supporting span highlighted + confidence + one-tap verify/reject/edit. Keyboard: V/R/E, arrows. Progress bar per paper.
3. **Batch heuristics:** claims sorted so low-confidence and high-impact (numeric) claims surface first; high-confidence qualitative claims can be bulk-verified after a sampling review (user verifies a random 10%; if clean, offers bulk-accept with explicit acknowledgment — a deliberate, logged relaxation of the gate).
4. **Conflict detection:** on claim verification, matcher finds existing claims with same (entity, property) and incompatible values (>2σ or >15% apart, unit-normalized) → creates a `conflict` object surfaced here and in the Gap workspace (a contradiction IS a gap candidate).
5. **Unit normalization:** domain pack ships a unit registry (pint-based); values stored in canonical units with original preserved.
6. **Entity resolution:** extracted entity mentions ("magnesium hydride", "MgH2", "β-MgH₂") resolved against project entity registry + domain pack canonical lists (for materials: composition-based matching via pymatgen normalization); ambiguous cases queue for human resolution.

### Wireframe description
Left rail: source list with extraction status (pending/running/needs-review/done) and per-source claim counts. Center: verification card stack — claim rendered as a structured form (fields editable inline), confidence chip, claim-type badge. Right: source PDF auto-scrolled to the supporting passage, span highlighted in yellow; surrounding page visible for context. Bottom bar: verify/reject/edit buttons + queue progress ("14 of 61"). A "conflicts (3)" tab pulses when conflicts exist.

### User flow
Library → select sources → "Extract knowledge" → job status chips per source → notification "61 claims ready for review" → verification queue → each verify updates graph in background → completion screen: "48 verified, 9 rejected, 4 edited → 31 new graph nodes, 2 conflicts flagged" with CTA to Graph workspace.

### Backend logic
- Extraction job per source (queue `llm`): for each chunk window (chunk + neighbors), prompt with domain-pack schema → structured claim array with `supporting_span` (character offsets into chunk). **Verification sub-pass:** a second cheap-model call per claim batch checks "does the span actually entail the claim?" — claims failing entailment are dropped or confidence-penalized (this two-pass design is our main anti-hallucination mechanism at extraction time; Part 4.12).
- Span offsets validated server-side (span text must exist in chunk verbatim; else claim is flagged `span_invalid` and shown with whole-chunk context).
- Claim write: `status=proposed`. Verify endpoint flips to `verified`, stamps user, emits event; graph materializer consumes the event (3.4).
- Numeric parsing: value/unit/uncertainty parsed deterministically (regex + pint), never trusted from the LLM alone; mismatch between LLM fields and deterministic parse → flag.
- Conflict matcher: on verified measurement claims, SQL match on (entity_id, property_id) + unit-normalized comparison.

### Frontend components
`ExtractionQueuePanel`, `ClaimCard` (structured form renderer driven by claim-type JSON schema from domain pack), `EvidenceSnippet` (PDF-span highlighter), `ConfidenceChip`, `ConflictTab`, `BulkVerifyDialog` (with sampling flow), `EntityResolveModal`.

### AI integration
Extraction (capable model, schema-constrained), entailment verification (cheap model), entity-resolution suggestions (cheap model over candidate list). All calls logged as traces (Part 4.9) linked from each claim's "how was this extracted?" menu item.

### Edge cases
- Tables & figures: tables extracted as atomic chunks → table-specific extraction prompt; figures NOT extracted in MVP (claims from figures are the #1 hallucination source; roadmap: vision-model figure reading with mandatory human review, never bulk-verifiable).
- A paper with 200 extractable claims → cap 60/source by confidence, "extract more" explicit action (protects verification budget — an unverified pile is worse than a smaller verified set).
- User edits a claim so it no longer matches the span → claim stores both `extracted_form` and `human_form`; provenance shows the delta (the human is allowed to override; the record shows it).
- Same claim in 5 papers → claims stay per-source; the *relation* they support aggregates them (evidence count on the edge).
- Retracted paper detected (Crossref retraction watch) → all its claims flagged, downstream objects citing them get health warnings. (Ship in v1.1; design the flag columns now.)

### Database tables
`extraction_jobs`, `claims`, `claim_fields` (typed EAV for domain-pack fields; see Part 10 discussion of EAV vs JSONB — we choose JSONB + typed views), `entities`, `entity_aliases`, `properties`, `conflicts`, `traces`.

### Future improvements
Figure/plot digitization (vision models), cross-document coreference, active-learning loop (verification decisions fine-tune extraction ranking), per-lab custom claim types, automatic PRISMA data-extraction table export.

---

## 3.4 Knowledge Graph Workspace

### Purpose
Make the project's accumulated knowledge *navigable and computable*: entities as nodes, claim-backed relations as edges. This is both a UX centerpiece (the "wow" surface) and the substrate for gap detection. Design honesty: graph *visualizations* are usually demo candy that users abandon. Ours must be a working surface — every analytical question ("what do we know about Ti-doped MgH₂?") should be answerable here faster than by re-reading notes, or the workspace has failed.

### User stories
- As Marcus, I search "MgH₂" and get its neighborhood: properties measured (with values and sources fanned out), synthesis routes, dopants studied, papers involved — each edge expandable to its underlying claims.
- As Marcus, I compare two materials side-by-side: shared properties as a table generated from graph edges, discrepancies highlighted.
- As Ananya, I see node size/color encode evidence density, so "thin" areas of knowledge are visually obvious — priming gap intuition.
- As any user, I can add a manual node/edge (with a note as provenance) because the graph must also hold what I know that papers don't say.
- As Prof. Chen, I filter the graph to "last 30 days" and watch the project's knowledge growth as an animation (group-meeting candy that is *also* an audit).

### Features
1. **Graph canvas:** force-directed layout, WebGL rendering (Cosmograph/regl or sigma.js) for 5k+ nodes; hover previews; click → inspector.
2. **Node inspector:** entity card — type, aliases, canonical external links (Materials Project ID for materials), all touching relations grouped by predicate, all claims mentioning it, "ask about this node" AI action.
3. **Edge inspector:** predicate, direction, aggregated evidence list (claims + sources), confidence roll-up, conflict indicator if backing claims disagree.
4. **Query bar:** natural-language → graph query ("materials with desorption temperature below 150°C studied with DFT") compiled by AI to a structured filter (compiled query shown and editable — teaching + trust), executed over the store.
5. **Views:** saved filtered subgraphs (e.g., "dopant effects view"); table view of any edge set (the graph must always be flattenable to a sortable table — many scientists prefer tables and they are right to).
6. **Diff/time slider:** graph state as of any date (from events).
7. **Materials-pack extras:** property-value overlays (color nodes by desorption enthalpy), composition-based clustering.

### Wireframe description
Full-bleed canvas. Top: query bar + view switcher (Graph/Table) + saved views dropdown + time slider (collapsed by default). Right: inspector panel (400px, slides in on selection). Left: legend + filter stack (entity types, predicates, date range, evidence threshold, only-verified toggle — ON by default). Bottom-right: minimap + layout controls.

### User flow
Entry from dashboard/extraction-completion → canvas centered on most-connected recent entities → user searches or clicks → inspector → follows edges → either promotes an observation ("thin region" → "create gap candidate" action available on any selection) or exits to Gap workspace via prompt when gap candidates exist.

### Backend logic
- **Storage decision:** Postgres, not Neo4j, for MVP and probably v1: `entities` + `relations` tables with recursive CTEs for k-hop neighborhood (k≤3 covers all product queries), plus a materialized adjacency cache. Rationale: our graphs are small (10²–10⁴ nodes/project), transactional consistency with the rest of the schema matters more than graph-native traversal speed, and one database = one ops surface. Revisit if cross-project federation (year 2) demands real graph workloads. This is a deliberate boring-technology choice; challenge it only with load data.
- **Graph materializer:** event consumer; on claim verification, upserts entities (via resolution results) and relations, increments evidence aggregates; on claim rejection/retraction, decrements and prunes orphan edges. The graph is thus a *projection of verified claims* — rebuildable from scratch (`rebuild_graph(project_id)` is a maintenance command and our consistency escape hatch).
- NL→query: LLM compiles to a JSON filter DSL (whitelisted fields/operators), server validates against schema, executes as parameterized SQL. The LLM never emits SQL (injection + correctness).
- Neighborhood API: `GET /graph/neighborhood?entity=…&hops=2&filters=…` returns nodes+edges JSON, capped at 800 nodes with "expand" pagination per frontier node.

### Frontend components
`GraphCanvas` (WebGL), `NodeInspector`, `EdgeInspector`, `EvidenceList`, `GraphQueryBar` (with compiled-filter preview), `GraphTableView`, `TimeSlider`, `LegendFilterStack`, `SavedViewMenu`.

### AI integration
NL→query compilation; "summarize this neighborhood" (grounded summary with claim citations); "ask about this node" (scoped Q&A whose retrieval is restricted to the node's claims + chunks — scope shown in the answer header); gap-candidate suggestion on selections (hands off to Gap workspace).

### Edge cases
- Hairball (one entity with 500 edges) → predicate-grouped bundling; inspector paginates.
- Entity-resolution mistakes discovered late (two nodes are the same material) → merge tool (union edges, alias record, event logged, reversible); wrong merges are splittable because claims retain original mention text.
- Empty graph → empty state teaches the pipeline ("verify claims to grow the graph") with a sample-project screenshot.
- Contradictory edges → rendered dashed-red; click → conflict object.
- Manual edges with no claim backing → allowed, badged "asserted by you", provenance = user note. Never used as evidence by gap/hypothesis agents without explicit inclusion toggle.

### Database tables
`entities`, `entity_aliases`, `relations`, `relation_evidence` (join to claims), `graph_views`, `entity_merges`.

### Future improvements
Cross-project/lab graph federation with permissions, ontology alignment tools, subgraph export (RDF/GraphML/CSV), embedding-based "related entities you haven't connected", literature-scale pre-built domain graphs users can overlay (big data-moat play).

---

## 3.5 Research Gap Workspace

### Purpose
Systematically surface *candidate* gaps — absences, contradictions, and unexplored combinations in the project's knowledge — for human evaluation. Framing matters: **the system nominates, the scientist judges.** A "gap" the AI cannot ground in the graph is an hallucination risk; a gap the scientist confirms becomes the seed of a hypothesis. This stage is our sharpest differentiator — no competitor has a gaps surface — and also the most intellectually dangerous (a bad gap detector produces confident nonsense), so its outputs are the most heavily hedged in the UI.

### User stories
- As Marcus, I run gap analysis and get candidates like: "Nb₂O₅ catalysis is characterized for desorption kinetics (6 claims) but no claims address its effect on cycling stability — 4 adjacent dopants have both measured," each with the graph evidence laid out.
- As Marcus, I can dismiss a candidate with a reason ("known dead end — thermodynamically forbidden, see Fukai ch. 4"), and that dismissal is remembered (MemoryItem) so it's never re-proposed.
- As Ananya, each gap type comes with an explanation of *why this pattern constitutes a research opportunity* — the pedagogy layer.
- As any user, I can also declare gaps manually from anything I've noticed (graph selection, claim, or blank form).

### Features
1. **Gap detectors (hybrid deterministic + LLM):**
   - *Structural hole:* entity-pair/property combinations where similar entities (same class, ≥N shared predicates) have data and this one doesn't. Pure graph computation — no LLM, fully explainable.
   - *Contradiction:* conflict objects from extraction, elevated with context.
   - *Method gap:* property measured only by one method class (e.g., only DFT, never experimental) → validation gap. Deterministic over claim `method` fields.
   - *Recency/staleness:* active area whose newest claim predates a field-shifting event (LLM-assisted, lowest confidence tier).
   - *Stated open questions:* `open_question` claims extracted from papers' "future work" sections — the literature telling us its own gaps (high precision, low novelty; clearly labeled).
   - *LLM synthesis pass:* capable model reads the graph summary + detector outputs and proposes composite gaps, **required to cite graph nodes/claims for every element of the gap statement**; uncited elements are stripped or flagged.
2. **Gap cards:** statement, type badge, evidence panel (the subgraph that defines the absence — rendered as a mini-graph with the "hole" visually marked), novelty check results, status (candidate/confirmed/dismissed), dismissal-reason capture.
3. **Novelty spot-check:** before confirming, one-click targeted literature search ("has anyone actually done this?") scoped to the gap terms — because the gap may only exist in *our* library, not in the literature. Results shown; user judges. This check is strongly encouraged (confirm button shows a warning if skipped) but not forced.
4. **Ranking:** candidates scored on evidence density around the hole, detector confidence tier, and alignment with the project question (embedding similarity).

### Wireframe description
Kanban-esque three columns: Candidates / Confirmed / Dismissed. Cards show statement + type + confidence tier. Click → detail drawer (60% overlay): evidence mini-graph, per-element citations, novelty-check panel with its own search button and results list, confirm/dismiss actions with reason field. Top bar: "Run gap analysis" button with detector checklist + last-run timestamp.

### User flow
Graph workspace prompt or dashboard recommendation → "Run gap analysis" → progress (detectors run in seconds; LLM pass ~1 min) → candidates column populates → user opens each → runs novelty check → confirms or dismisses → confirmed gaps show "draft hypothesis" CTA → Hypothesis workspace.

### Backend logic
- Deterministic detectors: SQL/graph jobs (queue `cpu`), each emitting `gap_candidates` rows with `detector`, `evidence_refs[]`, `explanation_template_params`.
- LLM pass (queue `llm`): input = compressed graph summary (Part 4.4's context builder) + detector outputs; output schema forces `elements[]` each with `evidence_claim_ids[]`; server drops elements referencing nonexistent claims (hard grounding check).
- Novelty check: scoped federated search (reuses Literature backend) + cheap-model relevance read → verdict summary ("3 of 40 results appear to cover this; closest: …") with results linked.
- Dismissals write MemoryItems (`type=dead_end`) consumed by future detector runs as an exclusion list.

### Frontend components
`GapBoard`, `GapCard`, `GapDetailDrawer`, `EvidenceMiniGraph`, `NoveltyCheckPanel`, `DetectorRunDialog`, `DismissReasonForm`.

### AI integration
LLM synthesis detector; novelty-check relevance reading; "explain this gap type" pedagogy popovers (static content from domain pack, not live LLM — determinism where possible).

### Edge cases
- Sparse graph (<50 claims) → detectors refuse with guidance ("gap analysis needs more verified knowledge; current coverage: …") instead of hallucinating structure from noise. Hard floor, not a warning.
- The obvious-gap problem: structural holes that exist because they're not worth doing (unphysical combinations). Mitigations: domain-pack exclusion rules (e.g., composition constraints), dismissal memory, and the human gate. We accept a meaningful false-positive rate here; the UX cost of dismissing is 5 seconds, the cost of a missed real gap is a thesis.
- Gap invalidated by later literature import → gaps store their basis snapshot (event id); new conflicting claims flag the gap "evidence changed — re-review."
- Two students confirm overlapping gaps in a shared project → similarity warning at confirm time.

### Database tables
`gap_candidates`, `gaps` (confirmed), `gap_evidence`, `novelty_checks`, `memory_items` (dismissals).

### Future improvements
Cross-project gap mining (lab level), field-scale gap detection over pre-built literature graphs (premium feature with real moat), funding-call alignment ("this gap matches DOE FOA-XXXX topic 3b"), trend-weighted ranking.
