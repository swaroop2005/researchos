# PART 6 — MVP Definition (OpenAI Build Week, 5-day build)

> Owner: CEO + CTO + PM
> Revised after scope review. Context: **OpenAI Build Week, Education track, submission due July 21 5PM PDT.** Hard requirements: built with Codex (session ID submitted), GPT-5.6 powering the product, sub-3-minute video, public repo + README. Request Codex credits before **July 17 12PM PT** — calendar item, day 0.
> The revision principle: **fold, don't cut.** The earlier draft shipped 11 workspaces thin; this draft ships 5 surfaces deep. But the lifecycle chain (papers → claims → graph → hypotheses → plan → results) stays unbroken, because the chain is the product — cutting a link (e.g., extraction) to save a workspace silently converts us back into a chat wrapper with extra screens.

## 6.1 The MVP sentence (revised: one unforgettable moment)

*The user drops three papers into a new project and, in under sixty seconds, watches a knowledge graph assemble itself — claims extracted live, contradictions between the papers flagged in red — then verifies five claims with five keystrokes, receives three evidence-backed hypotheses (each citing the exact sentences for AND against it), gets a runnable experiment plan, executes a real ML-potential simulation, and scrubs the Research Replay to watch the entire project's reasoning history rebuild itself from nothing.*

The demo optimizes for **one memory**: "three papers → contradiction-aware graph → cited hypotheses → real simulation → replay, in three minutes." Everything not in that sentence is folded or gone.

## 6.2 The five surfaces (and what folded into each)

| Surface | Absorbs | What it shows |
|---|---|---|
| **1. Literature** | Extraction + verification | Search/upload, triage; claims appear as amber cards inline in the reader with highlighted spans; V/R/E keyboard verification. No separate extraction workspace — verification happens where the paper is. |
| **2. Knowledge Graph** | Gap workspace | Live-growing canvas; amber (proposed) vs green (verified) nodes; red dashed contradiction edges; "thin region" overlay replaces the gaps board — right-click a hole → "draft hypotheses here." |
| **3. Hypotheses** | — | Composer with evidence-for/against chips (mandatory against-section stays — it is the signature), quality checklist, one-click to plan. |
| **4. Experiment Planner** | Simulation + Results | Plan doc with fidelity ladder; **Run button embedded** — status, live log tail, and the results plot (computed values vs literature claims vs hypothesis threshold) render inside the plan detail. No separate run monitor or results workspace. |
| **5. Research Replay** *(the wow)* | Timeline + provenance story | Scrubber over the event log: the graph rebuilds from zero, claims fly in from their papers, hypotheses ignite when evidence links, the run lands. Doubles as the provenance audit: pause anywhere, click anything, see its sources. |

Invisible but present: memory (dead-end dismissals still recorded — one line of demo narration), events (powering replay), provenance chain (powering everything).

Explicitly **gone** from MVP (was "thin-shipped" in the earlier draft, now honestly deferred): standalone Dashboard (project opens straight into Literature or Graph), Gap board UI, Timeline feed UI, Memory workspace UI, recommendations engine, period summaries, health flags.

## 6.3 The 60-second moment: engineering it honestly

Target: 3 arXiv papers (pre-validated set) → graph with contradictions in <60s live.

- Parallelize per-paper: ingest → chunk → extract concurrently (3 papers × ~20 chunks); GPT-5.6 with structured outputs, 4 chunk-windows per call → ~15 calls, batched concurrency 8 → 25–40s wall-clock. Entailment pass runs behind (claims upgrade from "unchecked" to "checked" badge as it completes — visible rigor, no added latency).
- Graph materializes from *proposed* claims in amber immediately (MVP-only relaxation: the materializer accepts proposed claims but renders them amber; verification turns them green; **unverified never feeds hypothesis evidence** — the gate holds where it matters).
- Contradiction matcher runs on every claim insert (same-entity+property numeric comparison) — the red edge appearing live IS the moment.
- Honesty rails: papers in the video are real and disclosed; nothing pre-seeded in the recorded take except model warm-up; if a live run needs a retake, we retake — no splicing fake latency.

## 6.4 Build plan (Codex-first — the tool requirement is also the strategy)

Codex builds the majority of core functionality (judging criterion #1 = Codex-usage depth; keep one long `/feedback` session as the submission artifact). Human effort concentrates where taste lives: the object model, prompts, the verification UX, the replay choreography, the video.

- **D0 (today/tomorrow):** request Codex credits (**before Jul 17**); repo scaffold via Codex (compose stack, FastAPI skeleton, Next shell, migration 001 — all tables from Part 10 DDL, unchanged: schema is cheap, UI is not); MACE container smoke test; GPT-5.6 structured-output extraction spike on 1 validated paper.
- **D1:** ingest pipeline (upload + arXiv fetch, pymupdf, chunking, embeddings); extraction agent + entailment pass; Literature surface with inline claim cards + keyboard verification.
- **D2:** graph materializer (amber/green states) + contradiction matcher; Graph canvas (sigma.js) with live-insert animation (the animation is demo-critical — budget real time); thin-region overlay.
- **D3:** Hypothesist (GPT-5.6, evidence-against mandatory) + composer; Planner with 1 template (`substitution_energy_screen`) + local-ase adapter + embedded run/log/plot.
- **D4:** **Research Replay** (event-log scrubber; reuse graph canvas with time-filtered state — 1 day, not more); polish pass on the two money screens (verification cards, replay).
- **D5:** video production (script 6.6/Part 9), README + repo hygiene, Codex session curation, submission with buffer. **Submission goes in D5 evening, not deadline day.**

## 6.5 Cut-order when behind (last = first to die)

Thin-region overlay → hypothesis quality checklist → live-insert animation (fall back to refresh-on-verify) → arXiv search (upload-only demo). **Never cut:** inline verification UX, contradiction detection, evidence-against, real MACE run, Replay. Those five ARE the video.

## 6.6 Risks (revised for Build Week)

| Risk | L | Impact | Mitigation |
|---|---|---|---|
| 60s pipeline misses budget live | Med | High | Pre-validated paper trio; concurrency tuned D1; video allows honest retakes; worst case: narrate over 90s with a cut |
| Replay eats >1 day | Med | Med | It's a filtered re-render of existing canvas state — if scrubber drags, ship 4 fixed checkpoints ("chapter" buttons) |
| GPT-5.6 extraction quality on the trio | Low | Fatal | Validate the exact 3 papers D0; swap papers before swapping prompts |
| Codex session requirement mishandled | Low | Fatal (DQ) | One canonical session from D0; `/feedback` ID captured early, not reconstructed |
| Video >3:00 | High | High | Script at 2:35 (Part 9); ruthless beat timing |
| Credits window missed (Jul 17) | Low | High | Done D0, first task |

## 6.7 Tradeoffs accepted

Amber-graph-from-proposed-claims (display-only relaxation; evidence gate intact) — repay: config flag, default strict, post-hackathon. Single workflow template. Upload-first literature (search is secondary in a 3-min video). No auth beyond stub (single-user video). Model pin: GPT-5.6 for reasoning+fast tiers both (hackathon requirement + simplicity; the tier abstraction from Part 4 stays in code — swapping later is config). Everything else from the earlier Part 6 tradeoff list stands.
