# PART 9 — Hackathon Strategy (OpenAI Build Week, Education Track)

> Owner: CEO + whole team
> Revised for the actual event: **OpenAI Build Week** (deadline **July 21, 2026, 5PM PDT**), Education track, $15k first prize per track. Hard requirements: built with **Codex** (session ID via `/feedback` submitted, must show majority of core functionality), product powered by **GPT-5.6**, **video under 3 minutes** (public YouTube, audio must explain both Codex and GPT-5.6 usage), public repo with README + sample data. **Codex credits request due July 17, 12PM PT.**
> Strategic consequence: this is a *video* competition judged asynchronously, not a stage demo. Every design decision below optimizes for what survives a judge's second watch at 1.5× speed.

## 9.1 Judging criteria → our answer (map every beat to a criterion)

| Criterion | Our play |
|---|---|
| **Technological implementation** (Codex depth, working product) | Majority of code Codex-built from this blueprint's specs (the blueprint is the prompt corpus); one canonical session; video shows a 5-second Codex clip ("we spec'd, Codex built, we owned taste"); real GPT-5.6 structured-output pipeline + real MACE physics = visibly non-trivial implementation |
| **Design** (complete, coherent, beyond PoC) | Five folded surfaces, one unbroken lifecycle, consistent provenance language (amber→green, evidence chips) — coherence IS our thesis |
| **Potential impact** | Education track fit: the workflow teaches research process (authentic practice, not tutoring); named personas (student drowning in 60 PDFs; PI losing 5 person-years per graduation) |
| **Quality of idea** | Anti-chatbot stance + evidence-against requirement + Research Replay — three things judges haven't seen in 400 GPT-wrapper submissions |

## 9.2 The video script (2:35 target; hard wall 3:00)

Recorded product footage, tight voiceover, no talking heads. One continuous project. The structure is **one unforgettable moment, then proof it's real, then the wow.**

**[0:00–0:15] Cold open — no logo, straight into the pain.**
Screen: 14 tabs — Scholar, Zotero, Jupyter, Overleaf… VO: "A research project has no home. Papers here, notes there, simulations somewhere else — and the reasoning connecting them lives nowhere. This is ResearchOS." *(Education framing lands later; hook first.)*

**[0:15–1:15] THE MOMENT — three papers to contradiction-aware knowledge, 60 real seconds.**
New project → drag in 3 hydrogen-storage papers → extraction streams: claim cards appearing inside the papers with highlighted source sentences; the knowledge graph assembles itself live, amber. At ~0:50 a **red dashed edge** snaps in. VO: "Three papers in. GPT-5.6 reads every sentence, extracts typed claims — each pinned to the exact passage — and the graph builds itself. And there: these two papers *disagree* about MgH₂'s desorption enthalpy. It caught that on its own. Nothing here is trusted yet — everything is amber until a human verifies it." Then the trust beat: five keystrokes, five claims flip green, graph edges solidify. "Five seconds per claim. The scientist stays the authority."

**[1:15–1:50] Hypotheses with a spine.**
Right-click the thin region → three drafted hypotheses. Zoom on the **Evidence Against** section. VO: "It must argue against itself — every hypothesis cites the sentences that support it AND the ones that don't. If nothing argues against, it says so, and warns your library may be one-sided. That's not a chatbot answer; that's a research record. And it's how students learn what a real hypothesis looks like — the workflow is the curriculum."

**[1:50–2:15] Real physics.**
One click: experiment plan → Run. Live log, ~20s MACE-MP relaxation, then the plot: computed energetics, literature claims overlaid as bands, hypothesis threshold line. VO: "This is a real simulation — a machine-learned interatomic potential, running now, on a laptop-class worker. Your results and the literature land on the same plot, because underneath they're the same shape: evidenced claims."

**[2:15–2:35] The wow — Research Replay.**
Scrub to zero; the whole project rebuilds — papers, claims flying to the graph, the red conflict, hypotheses igniting, the run landing. VO: "Every decision, every source, every result — replayable. This is what reproducible research looks like. Hydrogen storage is just domain pack one; the core never says 'material.' Built in five days — spec'd by us, majority coded by Codex, reasoning by GPT-5.6. ResearchOS: the workspace where science lives."

Cut-beats if over 3:00: shorten cold open to 8s; trim run log to 5s. **Never cut:** the 60s moment, evidence-against, replay.

## 9.3 Codex strategy (criterion #1 is graded, treat it as a feature)

- **The blueprint is the prompt corpus.** Parts 3, 5, 10 (specs, DDL, contracts) feed Codex directly — this document was written to be executable by a coding agent. Workflow per surface: paste spec section → Codex implements → we review/steer → commit.
- One canonical Codex session from D0; `/feedback` session ID captured immediately and noted in the README (do not reconstruct at deadline).
- README section "How Codex built this": honest breakdown — Codex: scaffold, CRUD, pipeline plumbing, canvas integration, replay scrubber; humans: object model, prompts, verification UX choreography, physics validation. Judges reward candor and it doubles as the required "where Codex accelerated" statement.
- GPT-5.6 usage statement: extraction (structured outputs), entailment verification, hypothesis drafting, plan filling, interpretation — with the grounding-validation layer described in one README paragraph (implementation depth, visible without reading code).

## 9.4 Submission checklist (DQ-proof)

```
[ ] Jul 17 12PM PT: Codex credits requested (D0 — done first)
[ ] Public repo (MIT), README: setup, sample data (the 3 demo papers + seed
    script), .env.example, one-command compose up
[ ] Codex /feedback session ID in submission form + README
[ ] Video < 3:00, public YouTube, audio explicitly covers Codex AND GPT-5.6
[ ] Devpost form: Education track, all fields, submitted D5 EVENING (Jul 20),
    not deadline day
[ ] Fresh-clone test on a clean machine before submitting
```

## 9.5 Judge FAQ (README "FAQ" section — judges read async, pre-answer there)

**"Isn't this RAG with extra steps?"** RAG answers and forgets. This builds a persistent, human-verified, replayable knowledge structure — and closes the loop with real computed physics, which RAG cannot produce.

**"How do you prevent hallucination?"** Enforced, not requested: every claim must quote a verbatim source span (server-validated), numeric values re-parsed deterministically, a second-pass entailment check, identifier whitelists, and unverified content rendered amber and excluded from hypothesis evidence. Watch the video's amber→green beat.

**"Won't students cheat with this?"** Inverse: every object carries provenance and verification stamps; AI content is visibly marked until a human owns it. Professors get *more* inspectability, not less. The education value is the structured workflow itself — it teaches how research is done by making students do it properly.

**"Why hydrogen storage?"** Clean-energy urgency, tight community, and physics cheap enough to run live. The core schema is domain-agnostic; materials is plugin pack #1 (chemistry, comp bio, ML research follow the same skeleton).

**"What's real vs. mocked?"** Real: literature APIs, GPT-5.6 extraction/hypotheses, MACE-MP simulation, all provenance. Not built yet: cluster adapter (interface exists), multi-user, additional templates. Stated in README limitations — see 9.6.

## 9.6 Stated limitations (volunteered in README — credibility play)

Figure/table extraction excluded (top hallucination source — deliberate); ML-potential fidelity is screening-grade, labeled with error expectations in-product; graph knows only what you imported (novelty is checked against live literature search, judged by the human); single-user; one workflow template; amber-graph display relaxation (proposed claims render before verification — verification still gates hypothesis evidence).

## 9.7 Post-hackathon roadmap (30 seconds, closes README)

Weeks: strict-gate default, Zotero import, GROBID, cluster adapter, eval-gated CI. Months: multiplayer + advisor approvals, second domain pack (the domain-agnosticism test: one engineer, two weeks), lab memory + group dashboard (monetization per Part 8). The five-day build is stage one of the operating environment for science — Parts 1–8 of this blueprint are the rest of the map.
