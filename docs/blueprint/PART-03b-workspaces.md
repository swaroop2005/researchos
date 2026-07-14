# PART 3 (continued) — Workspaces 6–11

## 3.6 Hypothesis Workspace

### Purpose
Convert confirmed gaps and researcher intuition into **typed, falsifiable, evidence-linked hypothesis objects** — the intellectual center of the product. A ResearchOS hypothesis is not a sentence; it is a structure: statement + mechanism rationale + evidence for + evidence against + predicted observable + discriminating test sketch. This structure is itself the pedagogy: filling it teaches what a good hypothesis is.

### User stories
- As Marcus, from a confirmed gap I click "draft hypotheses" and get 2–4 candidate hypotheses, each with: falsifiable statement, proposed mechanism, supporting claims cited, *contradicting* claims cited (the system must argue against itself), a quantitative predicted observable, and a suggested test.
- As Marcus, I edit every field; my edits are tracked; the hypothesis is *mine* — the AI draft is scaffolding.
- As Ananya, a "hypothesis quality" checklist evaluates my draft (falsifiable? observable defined? evidence linked? scope bounded?) with explanations — a rubric, not a gate.
- As Prof. Chen, I comment on a student's hypothesis asynchronously; comments thread on the object.
- As any user, hypothesis status flows: `draft → active → supported / refuted / inconclusive / abandoned`, driven by linked experiment results, never auto-flipped (the system proposes a status change with evidence; the human confirms).

### Features
1. **Hypothesis composer:** structured form with AI-fill per section (each section independently draftable/regenerable), evidence pickers that search the claim store, live quality checklist.
2. **AI drafting from gap:** generates the 2–4 candidates; every evidence citation is a real claim ID (server-enforced); the "evidence against" field is mandatory in the generation schema — if the model finds none, it must say "no contradicting claims found in project" which renders as a warning ("nothing argues against this — is your library one-sided?"). This is a direct confirmation-bias countermeasure and a signature feature.
3. **Predicted observable:** typed field (property, direction/threshold, conditions, tolerance) — machine-readable so the Results workspace can later auto-compare measured vs. predicted.
4. **Competing hypotheses view:** side-by-side matrix of hypotheses vs. shared evidence — which observations each explains (a lightweight analysis-of-competing-hypotheses tool).
5. **Priority scoring:** user-set impact × feasibility grid; recommendation engine reads this.

### Wireframe description
Left: hypothesis list grouped by status, priority-sorted. Center: composer/detail — statement header, then collapsible sections (Mechanism, Evidence For [claim chips], Evidence Against [claim chips], Predicted Observable [structured mini-form], Test Sketch), each with an AI-draft button and human/AI-edit indicators. Right rail: quality checklist (live), comments thread, linked objects (gap ↑, experiments ↓), status control.

### User flow
Gap "draft hypothesis" → candidate picker (cards, choose 1..n to keep as drafts) → composer for refinement → checklist green-ish → mark `active` → "plan experiment" CTA → Experiment Planner. Manual path: blank composer from workspace header, link evidence by search.

### Backend logic
- Draft generation (queue `llm`, capable model): context = gap + its evidence subgraph + related claims (retrieval by embedding over claim texts) + domain-pack hypothesis heuristics + MemoryItems (dead ends). Structured output validated: claim IDs exist, observable parses against property registry, statement passes a falsifiability lint (cheap-model check: "what result would refute this?" must be answerable).
- Quality checklist: hybrid — deterministic checks (fields present, evidence count, observable typed) + cheap-model checks (falsifiability, scope), cached per content-hash.
- Status transitions: endpoint requires human principal; agent-proposed transitions create a `proposal` object surfaced as a card.
- Every hypothesis version snapshotted (append-only `hypothesis_versions`).

### Frontend components
`HypothesisList`, `HypothesisComposer`, `SectionAIDraftButton`, `ClaimPicker` (typeahead over claims), `ObservableForm`, `QualityChecklist`, `CompetingMatrix`, `CommentThread`, `StatusControl`.

### AI integration
Candidate generation; per-section regeneration; evidence-against retrieval (dedicated retrieval pass biased *toward* contradiction: nearest-neighbor claims with negated stance detection); checklist soft checks; "steelman the null hypothesis" action (writes a comment, not a field).

### Edge cases
- Hypothesis referencing later-rejected claims → integrity watcher flags "evidence weakened," lists affected links; status untouched (human decides).
- Non-falsifiable user hypothesis → checklist explains why, product does not block (professors insisted: students must be *allowed* to be wrong and corrected by humans).
- AI proposes a hypothesis semantically duplicating an existing one → embedding-similarity dedup at generation time; near-dupes shown as "similar to H-3."
- Gap with thin evidence → generation runs but candidates carry a "thin evidence basis" banner.

### Database tables
`hypotheses`, `hypothesis_versions`, `hypothesis_evidence` (claim links, stance: supports/contradicts), `observables`, `comments`, `proposals`.

### Future improvements
Bayesian-ish confidence tracking as results accrue, literature-watch per hypothesis (new papers auto-linked as candidate evidence), export as pre-registration document (OSF format — credibility play), lab-level hypothesis portfolio view.

---

## 3.7 Experiment Planner Workspace

### Purpose
Turn a hypothesis into an executable, costed, reviewable **experiment plan**: what to compute/measure, with which parameters, why each parameter, expected outcomes, and resource cost. The plan is the contract between thinking and execution — and the artifact an advisor can review *before* compute is burned.

### User stories
- As Marcus, from hypothesis H-3 I get a proposed plan: workflow template (e.g., "dopant substitution energetics screen"), a parameter table (structures, functional, k-points/cutoffs or ML-potential choice, convergence criteria) each with a rationale line, expected-outcome mapping ("if ΔH_des drops below 60 kJ/mol → supports H-3"), and a cost estimate (CPU-hours or seconds-on-laptop).
- As Marcus, I edit any parameter; dependent estimates recompute; rationale for my override is requested (one line — future-me thanks present-me).
- As Ananya, I pick "screening quality (ML potential, runs on our servers, free tier)" vs "publication quality (DFT, needs your cluster)" and the plan adapts — the fidelity ladder is explicit pedagogy.
- As Prof. Chen, I approve/annotate a plan before a student runs it (optional per-project policy toggle: "runs require approval").

### Features
1. **Workflow templates (domain pack):** parameterized DAGs. Hydrogen-storage pack ships: `structure_relaxation`, `substitution_energy_screen`, `hydrogen_binding_scan`, `desorption_enthalpy_estimate`, `convex_hull_stability`, `md_diffusion_estimate` (each defined as adapter-agnostic steps; Part 5.11).
2. **AI plan drafting:** hypothesis + template library + memory (past runs' convergence lessons) → filled plan with per-parameter rationales.
3. **Fidelity ladder:** mock → ML potential (MACE-MP) → DFT (via user's cluster) as a first-class plan attribute; expected error bars per rung shown honestly (e.g., "MACE-MP formation-energy MAE ~30–50 meV/atom — fine for ranking, not for absolute ΔH claims").
4. **Cost estimator:** per-template heuristic functions (system size, k-mesh, steps) → core-hours + wall-clock + queue estimate; ML-potential runs estimated in seconds.
5. **Expected-outcome matrix:** machine-readable mapping from result ranges → hypothesis implications (consumed by Results workspace).
6. **Plan review mode:** read-only view with comment threads + approve action.

### Wireframe description
Three-pane. Left: plan list per hypothesis. Center: plan document — header (hypothesis link, fidelity selector, status), workflow DAG preview (small, horizontal), parameter table (name, value, rationale, source-of-value chip: template-default/AI/human), expected-outcome matrix. Right: cost panel (estimate breakdown, target adapter selector), review/approval panel, memory hints ("past runs on Mg-slabs needed 0.01 eV/Å force tolerance — apply?").

### User flow
Hypothesis → "plan experiment" → template suggestion (accept or browse) → AI-filled draft → user tunes parameters → cost check → (optional advisor approval) → "Send to Simulation workspace" creates queued Runs.

### Backend logic
- Templates: YAML in domain pack — steps, parameter schema (types, ranges, defaults), cost model function ref, adapter requirements, output parsers ref.
- Draft filling (queue `llm`): structured output constrained by parameter schema; out-of-range values rejected server-side and regenerated with the violation in context (one retry, then defaults + flag).
- Cost models: pure functions in the pack (Python), executed sandboxed.
- Plan versioning append-only; a plan sent to execution is frozen (edits fork a new version).

### Frontend components
`PlanList`, `PlanDoc`, `DagPreview`, `ParamTable` (schema-driven form), `FidelitySelector`, `CostPanel`, `OutcomeMatrixEditor`, `ApprovalPanel`, `MemoryHintCard`.

### AI integration
Template selection + parameter filling with rationales; "explain this parameter" popovers (pack static content first, LLM fallback); plan critique action ("what's weak about this design?" — runs a red-team prompt, output as comments).

### Edge cases
- No template fits → generic "custom computation" template (free-form script step) with reduced automation; gap logged as pack feedback.
- Cost exceeds tier/cluster quota → plan saves fine, execution blocked with guidance (downshift fidelity, reduce scope).
- Hypothesis edited after plan drafted → staleness banner with diff.
- User overrides a parameter outside the template's validated range → allowed with warning + mandatory rationale (expert escape hatch, logged).

### Database tables
`experiment_plans`, `plan_versions`, `plan_parameters`, `workflow_templates` (pack-sourced, cached), `outcome_mappings`, `approvals`.

### Future improvements
DOE (design-of-experiments) support: parameter sweeps as first-class plan constructs with Latin-hypercube/grid strategies; wet-lab protocol templates (year 3); budget tracking per grant line.

---

## 3.8 Simulation Workspace

### Purpose
Execute and monitor runs through the **adapter layer** — local ML-potential execution, remote cluster submission, or mock — with uniform status, logs, artifacts, and provenance. The user experience of "running science" becomes watching a well-behaved CI pipeline instead of babysitting SSH sessions.

### User stories
- As Marcus, queued runs from my plan show live status (queued/running/completed/failed) with logs streaming; failed runs show the adapter's parsed failure reason ("SCF not converged in 200 steps") and an AI-suggested remediation drawn from memory + pack heuristics.
- As Ananya, I hit "run" on a screening plan and MACE-MP relaxations execute on the platform worker in seconds–minutes; I never see a queue script.
- As Marcus, for DFT rungs the system generates the input deck (Quantum ESPRESSO `pw.x` input) + a SLURM script, and either submits over my configured SSH credential or hands me a bundle to submit manually — my choice; results ingest either way (upload or automated pull).
- As any user, every run permanently records: exact inputs, code+version, adapter, machine, wall time, and links up to plan → hypothesis → gap → papers. Click any run, see why it exists.

### Features
1. **Run queue & monitor:** table of runs (status, step, progress, resource use), live log tail (SSE), cancel/retry.
2. **Adapters (Part 5.11 for the interface):** `mock` (returns template-shaped synthetic results, honestly labeled — for demos/teaching), `local-ase` (ASE + MACE-MP/EMT in a sandboxed worker container), `ssh-slurm` (input-deck generation, submission, polling, artifact pull), `manual` (generate bundle, user uploads outputs).
3. **Failure triage:** adapter-parsed error taxonomy per code (convergence, walltime, disk, bad-input); AI remediation suggestions grounded in taxonomy + MemoryItems; one-click "retry with suggested changes" (creates a new run version, never mutates the failed one).
4. **Artifact store:** every file in/out content-addressed (SHA-256) in object storage; structures rendered inline (3D viewer for CIF/POSCAR via 3Dmol.js).
5. **Provenance chain widget:** run → plan → hypothesis → gap → claims breadcrumb on every run page.

### Wireframe description
Left: run list with status chips and plan grouping. Center: run detail — status header, provenance breadcrumb, tabs: Overview (params, adapter, timings), Logs (streamed, searchable), Artifacts (file tree + previews + 3D structure viewer), Failure (when failed: parsed reason, suggestion card, retry button). Right rail: related runs (same plan), memory hints.

### User flow
Planner "send to execution" → runs created `queued` → adapter picks up (or bundle downloaded) → status streams → completion notification → "N results parsed" → Results workspace CTA. Failure path: failed badge → failure tab → suggestion → retry-with-changes (new run linked to old).

### Backend logic
- `runs` state machine: `draft → queued → submitted → running → completed | failed | cancelled`; transitions only via adapter callbacks or user actions; all transitions are events.
- Worker model: `local-ase` runs in resource-limited containers (CPU/mem/time caps per tier) pulled from queue `compute`; `ssh-slurm` adapter is an async poller (paramiko/asyncssh; poll interval 60s; idempotent state sync keyed by SLURM job id).
- Input-deck generation: pack templates (Jinja) + parameter injection + deterministic validation (e.g., `pw.x` input linted by parsing it back).
- Artifact ingestion: adapter declares expected outputs; parser functions (pack) extract structured `results` rows; parse failures store raw artifacts + flag for manual mapping.
- Secrets: SSH keys encrypted (KMS envelope), scoped per user, never readable back through API.

### Frontend components
`RunTable`, `RunDetail`, `LogViewer` (virtualized, follow-tail), `ArtifactTree`, `StructureViewer3D`, `FailureCard`, `ProvenanceBreadcrumb`, `AdapterConfigForm`.

### AI integration
Failure remediation suggestions; log summarization on demand ("what happened in this run?" — grounded in the actual log with line references); NO AI in the execution path itself (input decks are template-generated, deterministically validated — an LLM writing simulation inputs unchecked is how you burn 10k core-hours on garbage; LLM-assisted deck *drafting* exists only inside the custom-template flow with mandatory human review).

### Edge cases
- Cluster unreachable → runs stay `submitted-unconfirmed`, retried with backoff, user notified after 3 failures; manual-bundle fallback always offered.
- User's SLURM job cancelled outside our system → poller reconciles to `failed(external-cancel)`.
- Enormous artifacts (100GB trajectories) → adapter pulls only declared result files by default; full-artifact pull is opt-in with size warning; roadmap: leave-data-in-place references.
- Mock adapter misuse (student presents mock results as real) → mock results are watermarked in every render and export, stored with `fidelity=mock`, and excluded from hypothesis status evaluation by default. Non-negotiable.
- Same plan re-run → runs are versioned siblings; results workspace shows both with diff.

### Database tables
`runs`, `run_transitions`, `artifacts`, `adapter_configs`, `credentials` (encrypted), `parse_failures`.

### Future improvements
Managed cloud HPC (our compute margin), more adapters (LAMMPS, GROMACS, OpenMM, ORCA), container-pinned reproducible environments (run = image digest + inputs), AiiDA interop (import/export provenance), instrument adapters for wet-lab (year 3+).

---

## 3.9 Results Dashboard

### Purpose
Turn parsed run outputs and imported data into **decision-ready evidence**: visualize, compare against hypothesis predictions and literature values, and drive the human judgment that updates hypothesis status. The loop closes here — literature claims and own-data results meet on the same plot.

### User stories
- As Marcus, opening results for plan P-7 I see the key observable (desorption enthalpy per dopant) plotted, with literature claim values overlaid as reference bands (each band click-through to its claim → paper), and H-3's predicted threshold drawn as a line. The comparison I used to assemble manually across Zotero + notebooks is just… there.
- As Marcus, the system drafts an interpretation: "6 of 8 dopants fall below the predicted 60 kJ/mol threshold; Ti and V show the largest reduction, consistent with claims C-112, C-118; Zr contradicts C-131 (measured 71 vs literature 64±2) — possible causes: functional choice (this run: MACE-MP screening fidelity)…" — every assertion cites a run or claim; I edit and save it as a Finding.
- As Ananya, an anomaly panel flags outliers and fidelity caveats in plain language before I over-conclude from screening-quality numbers.
- As any user, "propose hypothesis status update" assembles the evidence and posts a proposal to the hypothesis (which I confirm there).

### Features
1. **Auto-views per template:** each workflow template ships default visualizations (e.g., substitution screen → bar chart by dopant with uncertainty; MD diffusion → Arrhenius plot). Zero-config first plot.
2. **Comparison layers:** toggle overlays — literature claims (unit-normalized, matched via graph on entity+property), hypothesis predicted observable, sibling runs at other fidelities.
3. **Analysis notebook cells:** lightweight computed cells (tables, derived quantities) with a constrained expression language over result data (not arbitrary code in MVP; Jupyter-grade compute is roadmap via export).
4. **Finding objects:** saved interpretation cards (text with mandatory citation chips to runs/claims) — findings are what feed memory and, later, manuscripts.
5. **Export:** every plot as PNG/SVG + CSV of its exact underlying data + a caption with full lineage ("data: runs R-41..48 (MACE-MP-0, ASE 3.23); refs: DOI …").

### Wireframe description
Top: scope selector (plan / hypothesis / run-set) + fidelity filter. Main: plot grid (default views), each plot with overlay toggles and an expand-to-full mode; beneath each, its data table (collapsible). Right rail: interpretation panel — AI draft button, editable rich text with citation chips, save-as-Finding; anomaly panel below. Findings list at bottom of workspace.

### User flow
Run-completion notification → results scope pre-filtered to that plan → default plots render → user toggles literature overlay → reads/edits AI interpretation → saves Finding → clicks "propose status update" → confirms on hypothesis → Recommendation engine picks up the closure and proposes next experiments (dashboard).

### Backend logic
- `results` rows are typed observables (entity, property, value, unit, uncertainty, conditions, fidelity, run_id) — the *same shape as measurement claims*, which is what makes literature overlay a join, not a project. (This symmetry is a core schema decision; Part 10.)
- View configs from template definitions; plot data endpoints return tidy JSON; rendering is client-side (visx/Recharts wrappers).
- Interpretation drafting (queue `llm`, capable model): context = results table + matched literature claims + hypothesis + plan expected-outcome matrix + fidelity metadata; schema forces `assertions[]` each with `evidence_refs[]`; unreferenced assertions rendered as speculation-badged.
- Anomaly detection: deterministic (IQR outliers, unit sanity, fidelity mismatch vs claim comparisons) + pack rules (physical bounds: negative enthalpy of a stable hydride → flag).

### Frontend components
`ScopeSelector`, `PlotGrid`, `ResultPlot` (overlay-capable), `DataTable`, `InterpretationPanel` (citation-chip editor), `AnomalyPanel`, `FindingCard`, `ExportMenu`.

### AI integration
Interpretation drafting (grounded, assertion-cited); anomaly explanation on demand; "compare with literature" narrative summaries. The stats/plots themselves are deterministic — AI narrates, never computes the numbers.

### Edge cases
- Unit mismatch literature-vs-results → normalization layer converts (kJ/mol H₂ vs eV/H₂ vs kJ/mol formula unit is a real minefield in hydrides); non-convertible pairs shown side-by-side with an explicit "not directly comparable" note rather than silently dropped.
- Mixed fidelities on one plot → forced visual distinction (hatching + legend) and excluded from status-update evidence unless user overrides.
- Zero results parsed (parser failure) → raw-artifact fallback view + manual mapping tool.
- Contradiction between own result and own earlier result → auto-creates a conflict object (same machinery as literature conflicts) — dogfooding our own epistemics.

### Database tables
`results`, `findings`, `finding_evidence`, `view_configs`, `anomalies`.

### Future improvements
Full notebook integration (Jupyter kernel per project with results pre-loaded as dataframes), uncertainty propagation, cross-plan meta-analysis, figure-quality export (matplotlib styles for journals), live dashboards for long campaigns.

---

## 3.10 Timeline Workspace

### Purpose
The project's history as a first-class surface: the append-only event log rendered as a navigable narrative. Serves reproducibility (what happened, in order, by whom), resumption (what was I doing), supervision (what has the student done), and writing (the "methods chronology" for papers).

### User stories
- As Marcus writing his paper, I scrub to March, filter to "runs + findings," and reconstruct exactly which analysis produced Figure 3 — in minutes.
- As Prof. Chen, I view a student's last two weeks: 40 claims verified, 1 hypothesis activated, 12 runs, 1 finding — a group-meeting update that wrote itself.
- As Ananya, milestone markers ("first verified claim", "first confirmed gap") gamify progress lightly.
- As any user, I can annotate any point ("advisor meeting: decided to drop V-doping line — see note") — decisions become part of the record.

### Features
1. **Event stream views:** chronological feed; density heat-strip (GitHub-contributions-style) for navigation; filter by object type, actor (human/agent), stage.
2. **Period summaries:** AI-written weekly rollups (grounded in events, cached) — the "lab notebook narrative" nobody writes manually.
3. **Milestones:** auto (first-X events) + manual markers.
4. **Decision annotations:** typed note events (`decision`, `meeting`, `idea`) — the connective tissue formal objects miss.
5. **Snapshot links:** any timeline point links to "graph as of then" (Graph workspace time slider) — one mechanism, two surfaces.

### Wireframe description
Horizontal heat-strip on top (whole project duration); below, vertical feed for selected window; left filter rail; sticky period-summary card at each week boundary; annotation composer inline on hover between events.

### User flow / Backend / Frontend (compact — this workspace is deliberately thin)
Pure read-model over `events` + `annotations`; summaries by Scribe agent (weekly cron + on-demand), stored in `period_summaries`. Components: `HeatStrip`, `EventFeed`, `PeriodSummaryCard`, `AnnotationComposer`, `FilterRail`.

### AI integration
Scribe summaries (grounded: every summary sentence lists event ids, rendered as hover popovers); "explain this period" on-demand.

### Edge cases
Agent event floods (default filter hides low-signal agent events); timezone honesty (store UTC, render local, exports show both); very long projects (year-level zoom aggregates to summaries).

### Database tables
`events` (the log — already exists as infrastructure), `annotations`, `period_summaries`, `milestones`.

### Future improvements
Export as methods-section chronology draft; grant progress-report generator (real PI money-maker); cross-project lab timeline.

---

## 3.11 Memory Workspace

### Purpose
The project's (later: the lab's) **distilled durable knowledge** — decisions, insights, failure lessons, preferences, dead ends — curated and retrievable, both by humans browsing and by every agent's context builder. Memory is what makes project #2 faster than project #1; it is the compounding asset and the long-term moat (Part 4.2 for the architecture; this section is the human-facing surface).

### User stories
- As Marcus, when I dismiss a gap, close a hypothesis, or annotate a failure fix, the system proposes a distilled MemoryItem ("Nb₂O₅ >5 wt% loading destabilizes cycling — dead end per C-201, R-33"); I approve/edit it in one click.
- As Marcus, six months later, drafting a plan that would revisit that dead end, the memory surfaces automatically as a hint card in the planner — memory that finds *me*.
- As Ananya, I browse memory by category (Decisions / Insights / Failures / Preferences / Dead ends) like a project FAQ.
- As Prof. Chen (year 2), lab-level memory aggregates across projects with provenance intact.

### Features
1. **Memory inbox:** agent-proposed items awaiting approval (same propose→verify pattern as claims — memory is too important to auto-write).
2. **Browse & search:** category tabs, full-text + embedding search, provenance links on every item.
3. **Injection transparency:** every place a memory influenced an AI output shows a "memory used: [items]" disclosure (trust + debuggability).
4. **Lifecycle:** items can be edited, deprecated (kept, marked outdated, excluded from injection), or promoted to lab level (year 2).

### Wireframe description
Inbox strip on top (pending proposals as cards with approve/edit/dismiss). Below: category-tabbed list; item cards show text, category badge, provenance chips, usage count ("injected into 7 agent contexts"). Detail drawer: full provenance, usage log, lifecycle controls.

### User flow
Mostly ambient: proposals arrive from lifecycle events (dismissals, failures resolved, findings saved, status changes); user triages inbox weekly (dashboard nudges). Direct: "remember this" action available on every object in the app (creates a draft item pre-filled).

### Backend logic
- Scribe agent listens to distillation-trigger events; drafts items (cheap model, template-heavy); dedup against existing memory by embedding similarity before proposing.
- `memory_items`: text, category, embedding, provenance refs, status (proposed/active/deprecated), usage_count.
- Retrieval API used by the context builder (Part 4.4): top-k by embedding + category filters + recency/usage boosts; hard cap per context (default 5 items) to prevent memory crowding out live evidence.

### Frontend components
`MemoryInbox`, `MemoryCard`, `CategoryTabs`, `MemoryDetailDrawer`, `RememberThisButton` (global), `MemoryUsageDisclosure` (rendered inside AI outputs elsewhere).

### AI integration
Distillation drafting; retrieval for all agents; periodic consolidation proposal ("these 3 items overlap — merge?").

### Edge cases
- Wrong memory poisoning future outputs → deprecation + usage log shows exactly which outputs it touched (blast-radius audit); outputs are re-flaggable.
- Memory contradicting new verified claims → integrity watcher flags the item.
- Over-accumulation → usage-count decay surfacing candidates for deprecation review.
- Privacy: personal preferences ("Marcus prefers eV") are user-scoped, not project-scoped.

### Database tables
`memory_items`, `memory_usage_log`, `memory_provenance`.

### Future improvements
Lab/org memory tiers with permissioned inheritance; onboarding packs ("new student inherits the group's dead-end list" — the killer PI feature); memory analytics (which memories save the most time); cross-project transfer suggestions.
