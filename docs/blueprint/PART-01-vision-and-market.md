# PART 1 — Vision, Market, and Positioning

> ResearchOS Internal Design Specification, v0.9 (pre-seed draft)
> Status: Living document. Every section owned by a named role. Challenge anything.

---

## 1.1 Vision

**ResearchOS is the operating environment for scientific research.**

Every knowledge-work discipline that became 10x more productive in the last decade did so because a single tool became the *place where the work happens*, and intelligence was embedded into that place:

| Discipline | Before | After | The unlock |
|---|---|---|---|
| Programming | vim + man pages + Stack Overflow | Cursor / Claude Code | AI embedded in the editor, aware of the whole repo |
| Design | Photoshop + email + redlines | Figma | Multiplayer canvas, components as shared state |
| Writing docs | Word + attachments | Notion / Google Docs | Live shared state, blocks as structure |
| Finance ops | Excel + email | Ramp / Brex-class tools | Workflow-native automation |

Scientific research has had **no such consolidation**. The average PhD student runs their project across 12–18 tools with zero shared state between them. The "repo" of a research project — its papers, claims, hypotheses, experiments, results, and decisions — exists nowhere. It lives partially in a Zotero library, partially in a Jupyter notebook, partially in an Overleaf draft, and mostly in the researcher's head. When the researcher graduates, the project's institutional memory graduates with them.

Our vision: **a research project becomes a first-class digital object** — a structured, persistent, AI-navigable workspace containing the full lifecycle from literature to publication — and ResearchOS is where that object lives.

The ten-year outcome we are building toward: when a scientist anywhere in the world starts a new investigation, the default first action is `researchos new project`, the same way a developer's default is `git init`.

## 1.2 Mission

**Make every researcher — from undergraduate to principal investigator — dramatically more productive by embedding AI into every stage of the research lifecycle, without ever replacing the researcher's judgment.**

Three commitments that operationalize the mission:

1. **Augment, never automate the scientist away.** Every AI output is a *proposal* with provenance. The human accepts, edits, or rejects. There is no "run my PhD" button, and there never will be — not for safety theater reasons, but because unverifiable automation produces unpublishable science.
2. **Structure over chat.** The AI's intelligence is delivered through structured workspace actions (extract, link, rank, plan, analyze), not through a conversational sidebar. Chat is a fallback affordance, never the primary interface.
3. **Provenance is non-negotiable.** Every claim the system surfaces is traceable to a source document, a dataset, or a computation. An unsourced statement is rendered visually as speculation and can never silently enter the knowledge graph.

## 1.3 Core Philosophy

### 1.3.1 The Cursor analogy, taken seriously

"Cursor for research" is our elevator pitch, but the analogy is load-bearing and worth dissecting, because most teams that say this build the wrong thing (a chatbot next to a PDF viewer).

What actually makes Cursor work:

1. **The AI sees the whole project state.** Cursor's autocomplete is good because it has the repo, the open buffers, the diagnostics, the git history. The equivalent for us: the AI sees the project's papers, extracted claims, knowledge graph, hypotheses, experiment history, and results — automatically, without the user pasting context.
2. **The unit of AI interaction is a domain action, not a message.** In Cursor you press Tab to accept an edit; you don't ask "please write a for loop." In ResearchOS the unit is: *extract claims from this paper*, *find gaps in this graph region*, *draft an experiment plan for this hypothesis*, *explain this anomaly in run #12*.
3. **The human stays in the driver's seat at the artifact level.** Cursor proposes diffs; the human owns the codebase. ResearchOS proposes claims/hypotheses/plans; the human owns the research record.
4. **The tool is better than the sum of its integrations.** Cursor didn't replace git, terminals, or language servers — it orchestrated them. We do not replace Quantum ESPRESSO, arXiv, or Zotero — we orchestrate them.

### 1.3.2 What ResearchOS is NOT (design fences)

These fences exist because each is a failure mode we've watched other teams fall into:

- **Not a chatbot.** Failure mode: "ChatGPT with a PDF library" — the user gets answers, not a research record. Sessions evaporate. (This killed the differentiation of a dozen "chat with papers" startups in 2023–24.)
- **Not an autonomous scientist.** Failure mode: agent runs 40 steps, produces a beautiful wrong answer, user can't audit it, trust collapses permanently. (See the backlash cycle around fully-autonomous "AI scientist" demos: impressive papers, zero retained users among working scientists.)
- **Not a simulator.** Failure mode: we spend three years rebuilding 5% of VASP badly. Simulation codes are 30-year moats maintained by domain communities. We are the layer above them.
- **Not an AI tutor.** Failure mode: content treadmill, LMS sales cycles, no wedge into real research. Education value comes from doing authentic research with guardrails, not from lessons.
- **Not a reference manager with AI.** Failure mode: Zotero-plus. Literature is stage 1 of 10 in our lifecycle; competing on citation management is competing for the least valuable stage.

### 1.3.3 The structural bet

Our core technical bet: **research has a universal skeleton, and domains differ only in the flesh.**

The skeleton (domain-agnostic): question → literature → knowledge → gap → hypothesis → experiment design → execution → analysis → interpretation → memory → next question.

The flesh (domain-specific): what counts as a "paper source" (arXiv vs PubMed), what an "experiment" is (DFT relaxation vs wet-lab assay vs ML training run), what "results" look like (adsorption energy vs IC50 vs validation loss), and which external tools execute the work.

If the bet is right, we build the skeleton once and ship domains as **plugin packs** (source connectors + entity ontologies + experiment adapters + analysis templates). Hydrogen storage materials is domain pack #1.

**Honest counter-argument (we must hold this tension):** biology wet-lab research and pure-math research stress the skeleton hard — wet lab has physical-world logistics (LIMS, inventory, instruments) and math has no "experiment execution" at all. We mitigate by choosing computational domains first (materials, comp chem, comp bio, ML research), where "experiment = computation" and the skeleton fits almost perfectly. Wet-lab is a year-3 problem and may require partnership (e.g., Benchling integration) rather than replacement.

## 1.4 Problem Statement

### 1.4.1 The fragmentation problem (primary)

A single computational materials project today touches, at minimum:

- **Discovery:** Google Scholar, Semantic Scholar, arXiv, Web of Science, Scopus
- **Reading/managing:** Zotero/Mendeley, local PDF folders, browser tabs
- **Notes/synthesis:** Notion/Obsidian/OneNote, paper margins, lab notebooks
- **Data:** Materials Project, NOMAD, OQMD, ICSD, supplementary ZIPs
- **Compute:** VS Code, Jupyter, Python/pymatgen/ASE, cluster SSH, SLURM scripts
- **Simulation:** VASP/Quantum ESPRESSO/LAMMPS input decks, hand-rolled bash pipelines
- **Analysis:** matplotlib scripts, Excel, OriginLab
- **Writing:** Overleaf, Word, EndNote fights
- **Collaboration:** email attachments named `results_final_v3_ACTUAL.xlsx`, Slack, group meetings

The cost is not just tool-switching friction. The deeper costs:

1. **No shared state.** The hypothesis in your head, the papers in Zotero, and the simulation in SLURM have no machine-readable connection. Nothing in the stack knows *why* run #47 exists.
2. **Irreproducibility by default.** The provenance chain (paper → claim → hypothesis → input deck → result → figure in the manuscript) is reconstructed manually at paper-writing time, from memory, months later. This is where reproducibility dies — estimates of irreproducible published findings run 50–70% in several fields, and workflow opacity is a leading cause.
3. **Memory loss at every transition.** Student graduates → project knowledge evaporates. Six-month gap → "what was I thinking?" costs weeks. Group of 20 → the same literature gets re-reviewed five times.
4. **The literature has outgrown human bandwidth.** >5M papers/year; materials science alone >100k/year; hydrogen storage specifically ~3–4k/year. Nobody can read their sub-field anymore. Every literature review is stale on arrival.

### 1.4.2 The pedagogy problem (secondary, strategic)

Students are taught scientific *content* but not scientific *process*. A first-year PhD student typically wastes 6–18 months learning by osmosis: how to do a literature review that converges, how to spot a real gap vs. an unpublishable one, how to formulate a falsifiable hypothesis, how to design a minimal discriminating experiment, how to keep a research record. Advisors have no scalable way to teach this. A tool that *structures* the process teaches the process as a side effect — the same way git teaches branching discipline and Figma teaches component thinking.

This is why we credibly fit the Education category without building a tutor: **the product's workflow IS the curriculum.**

### 1.4.3 Why now

1. **LLMs crossed the extraction threshold (2024–25).** Frontier models can now read a materials science paper and extract structured claims (composition, property, value, conditions, method) at reviewer-plausible precision when constrained with schemas and verification. This was not true in 2022.
2. **Long context + tool use.** A model can hold an entire project's distilled state (not raw PDFs — the distilled graph) in context and act on it with tools. This makes "AI that knows your whole project" implementable.
3. **ML interatomic potentials (MACE, CHGNet, M3GNet, UMA) collapsed simulation cost.** Screening-quality energetics that needed a DFT cluster in 2020 now run on a laptop CPU in seconds. This means our demo — and our education tier — can run *real* physics, not mocks. This is a quietly huge enabler for us and underappreciated by competitors.
4. **Open scholarly infrastructure matured.** Semantic Scholar API, OpenAlex, Crossref, arXiv bulk access, Unpaywall — literature metadata and a large fraction of full texts are programmatically accessible without publisher deals for the first time.
5. **Cultural readiness.** Post-Cursor, knowledge workers now *expect* AI embedded in their primary tool. Scientists are late adopters of workflow tools but fast adopters of anything that visibly compresses time-to-result (see: overnight adoption of AlphaFold, ChatGPT for paper drafting).

## 1.5 Market Analysis

### 1.5.1 Market sizing

**Who is a "researcher"?** ~10M full-time-equivalent researchers globally (UNESCO/OECD), plus ~5M graduate students in research degrees, plus a long tail of undergrads doing thesis work (~20M touch research in some form).

**TAM (broad):** Research productivity software. Adjacent markets that already monetize:
- Scientific software & informatics: $10B+ (LIMS, ELN, simulation licenses; Benchling alone valued ~$6B at peak on wet-lab bio ELN)
- Reference/lit tools: smaller but proven willingness to pay (EndNote, Papers, Scite, Elicit subscriptions)
- Simulation software: $8B+ (Ansys, Dassault, Schrödinger — Schrödinger's software segment alone ~$150M+/yr shows computational science pays)
- Academic institutional spend: universities pay $100k–$3M/yr for Web of Science/Scopus site licenses — proof that institutions pay 6–7 figures for *research infrastructure*.

A defensible way to frame TAM: 10M researchers × $500–2,000/seat/yr blended (student ↔ industry) → **$5–20B** serviceable market for a true research operating environment, plus compute margin on managed simulation.

**SAM (5-year):** computational researchers (materials, chemistry, comp bio, ML) in academia + industry R&D: ~1.5–2M seats → $1–3B.

**SOM (18 months):** hydrogen storage / energy materials groups + adjacent computational materials: ~2,000 active research groups globally, ~30k researchers; land 100 groups → ~2,000 seats. Small revenue, but this is a wedge-and-expand play; the wedge exists to prove the skeleton.

**Honest weakness:** academia is a miserable primary market — grant-cycle procurement, price sensitivity, single-seat champions who graduate. Our answer (detailed in Part 8): free/cheap for students *as the distribution engine*, monetize labs (PI grant budgets have a line item for software+compute), industry R&D (real budgets), and eventually institutions. Every successful academic-rooted company (Overleaf, GitHub, Benchling, Mathematica) followed some variant of this.

### 1.5.2 Market timing risks

- **Frontier labs go vertical.** OpenAI/Anthropic/Google could ship "research mode" products. Mitigation: they build horizontal chat-first experiences; our moat is workflow structure + domain adapters + the accumulated project graphs (switching cost = your lab's entire research memory). Also, we are model-agnostic consumers of their APIs — their improvement is our improvement.
- **FutureHouse / Sakana-style autonomous-science labs win mindshare.** Mitigation: they target automation (replace), we target augmentation (record + verify). Different buyer psychology; working scientists distrust automation but adopt leverage.
- **Publisher/incumbent bundling.** Elsevier/Clarivate bolt AI onto Scopus/WoS. Mitigation: they monetize *access to literature*, structurally can't build an open workspace that treats their content as one commodity source among many; also their AI record is poor and trust among researchers is low.

## 1.6 Why Existing Tools Fail

Each existing tool solves one lifecycle stage and treats its output as terminal, when it's actually input to the next stage:

| Tool | What it does well | Why it fails as the research home |
|---|---|---|
| **Google Scholar / arXiv** | Discovery breadth | Search results are dead ends: no extraction, no project context, no memory of what you already triaged |
| **Semantic Scholar / OpenAlex** | Structured metadata, citation graph | Infrastructure, not workflow; no notion of *your* project |
| **Elicit / Consensus / SciSpace** | AI question-answering over literature | Chat/table paradigm; output is an answer, not a durable knowledge structure; lifecycle stops after "literature" |
| **Scite** | Citation-context classification | Single feature; a signal, not a workspace |
| **Undermind / Deep-research modes** | Deep one-shot lit reviews | One-shot: brilliant report, then amnesia; no graph, no downstream lifecycle |
| **Zotero / Mendeley** | PDF + citation management | Stores documents, not knowledge; zero AI-native structure; plugin ecosystem is duct tape |
| **Notion / Obsidian** | Freeform notes, linking | Structure is manual labor; AI is a bolt-on autocomplete; no domain awareness; the graph is only as good as your discipline at 2am |
| **Jupyter / VS Code** | Computation | No connection to why the computation exists; notebooks are famously irreproducible (execution-order chaos) |
| **AiiDA / Fireworks / Snakemake** | Workflow provenance for simulations | Expert-only, config-heavy, zero literature/hypothesis layer; provenance starts at the input file, not at the idea |
| **Benchling / ELNs** | Wet-lab records, compliance | Bio-wet-lab-specific; record-keeping-first, intelligence-absent; no literature/hypothesis lifecycle |
| **Overleaf** | Collaborative writing | Endpoint tool; ingests the research record, doesn't hold it |
| **Galaxy / KNIME** | Visual pipelines | Pipeline ≠ project; no knowledge layer |

**The pattern:** every tool is a *stage silo*. The connective tissue between stages — which is where reasoning, provenance, and memory live — is implemented today in the researcher's brain and in filenames. That connective tissue is our product.

**Second pattern:** every "AI for research" entrant since 2023 chose chat as the interface, which structurally prevents accumulation. A chat answer is consumed and discarded; a graph node is accumulated and compounds. We are betting on accumulation.

## 1.7 Competitive Analysis

### Direct-ish competitors

**Elicit (Ought spinout).** Strongest brand in AI-for-literature. Systematic-review workflows, data extraction into tables. *Strengths:* extraction quality focus, trust-forward UX, real revenue. *Weaknesses:* lifecycle ends at literature synthesis; no project object, no hypothesis/experiment layer, no domain compute. *Our angle:* Elicit is our Literature Workspace as a whole company. We interoperate (import Elicit-style tables) and extend downstream.

**Consensus / SciSpace / Scholarcy.** Consumer-grade paper Q&A and summarization. Race-to-the-bottom pricing, thin moats, chat-first. Not a threat to the workspace thesis; they validate demand for stage 1.

**FutureHouse (nonprofit, agents for science: PaperQA, Aviary, Robin).** Serious technical team, open-source components. *Strengths:* best-in-class paper-QA benchmarks, credibility. *Weaknesses:* autonomous-agent framing, no product surface for working scientists' daily workflow, nonprofit structure limits GTM. *Our angle:* potentially a component supplier (PaperQA-style verification) more than a competitor; watch closely.

**Sakana AI / "AI Scientist" projects.** Full automation of the research loop for ML papers. Impressive demos, near-zero adoption by working scientists (output trust problem). Validates the ceiling of automation-first; strengthens our augmentation-first positioning.

**Iris.ai, Scinapse, ResearchRabbit, Litmaps, Connected Papers.** Literature mapping/visualization. Feature-depth companies; graph *visualization* without graph *utilization*. We subsume their value in one workspace tab.

**AiiDA / Materials Project ecosystem (pymatgen, atomate, Jobflow).** The incumbent stack for computational materials workflows. *Critical insight:* these are our **partners and substrate**, not competitors — we generate atomate-compatible workflows and read Materials Project data. Competing with them would be like Cursor competing with git.

**Notion AI / Microsoft Loop / Google NotebookLM.** Horizontal knowledge tools with AI. NotebookLM is the most dangerous: source-grounded, free, Google-distributed, and drifting toward research use. *Our defense:* no lifecycle structure, no domain adapters, no compute, no provenance schema, no institutional features. But NotebookLM sets user expectations for grounded AI — good for us on trust norms, bad for us on "why pay?"

### Competitive positioning summary

Nobody owns the **vertical slice through the lifecycle**. Everyone owns a horizontal stage. The defensible position is the *project object* + *provenance chain* + *domain adapter ecosystem*. Network effects arrive later via shared graphs within labs (your advisor's project memory becomes your starting point) and a plugin marketplace.

## 1.8 Product Positioning

**Category:** AI-native research workspace (we will have to create/name this category; "research OS" is our label and we should own it aggressively in content marketing).

**One-liner:** *Cursor for scientific research.*

**Two-liner for scientists:** ResearchOS is a workspace where your entire research project — papers, extracted knowledge, hypotheses, simulations, results — lives as one connected, AI-navigable object. The AI works inside every stage; you approve everything; every claim has a source.

**For educators:** ResearchOS teaches students how research is actually done by structuring authentic research practice — not by tutoring them about it.

**Positioning axes:**

- *vs. chat tools:* accumulation vs. amnesia. "Your chat history is not a research record."
- *vs. reference managers:* knowledge vs. documents. "Zotero stores PDFs. We store what the PDFs claim."
- *vs. workflow engines:* idea-to-result provenance vs. input-to-output provenance.
- *vs. autonomous science:* leverage vs. replacement. "You stay the scientist."

## 1.9 Unique Value Proposition

For each persona, the single sentence that closes them:

- **PhD student:** "Your entire project in one place, and an AI that has actually read everything you've read — cut months off your literature review and never lose the thread of your own project again."
- **Professor/PI:** "See every student's project state at a glance, and stop losing five years of group knowledge every time someone graduates."
- **Undergrad/MS student:** "Do real research with training wheels: the workflow itself teaches you what your advisor never has time to."
- **Industrial researcher:** "Idea-to-result provenance your legal and QA teams will love, with AI acceleration your competitors don't have."
- **The compounding UVP (all personas):** every project makes the next project faster, because research memory persists and transfers.

## 1.10 Design Principles

These ten principles resolve day-to-day design disputes. When two features conflict, the lower-numbered principle wins.

1. **Provenance or it didn't happen.** Every AI-surfaced statement carries machine-readable lineage to a source (paper chunk, dataset row, computation). Unsourced text is visually quarantined as speculation.
2. **Propose, don't commit.** AI writes to a staging layer; humans promote to the record. The research record is append-only and human-owned.
3. **The workspace is the interface; chat is the escape hatch.** Every AI capability must first exist as a contextual action on a domain object. If a capability only works via chat, it isn't done.
4. **Never block the scientist.** Every AI feature degrades gracefully to a manual workflow. AI down ≠ product down. (Also the answer to "what if the model is wrong": the manual path is always visible.)
5. **Structure is the product.** Prefer typed objects (Claim, Hypothesis, Gap, Run) over freeform text everywhere. Freeform is allowed inside objects, never instead of them.
6. **Domain-agnostic core, domain-rich edges.** The skeleton never contains the word "material." Domain knowledge lives exclusively in plugin packs.
7. **Show your work.** Every agent action produces an inspectable trace: inputs, retrieved context, tool calls, output. One click from any output to its trace.
8. **Respect the existing stack.** Import from and export to Zotero, BibTeX, Jupyter, GitHub, Overleaf. Data hostage-taking is short-term retention and long-term death.
9. **Teach by structure, not by content.** Educational value ships as guardrails, explanations-on-demand, and workflow scaffolds — never as courseware.
10. **Fast is a feature.** Literature triage, graph navigation, and result browsing must feel like Linear, not like an enterprise portal. Sub-100ms interactions for navigation; AI latency always backgrounded with optimistic UI.

## 1.11 Future Vision (3–7 years)

**Year 1 — the single-player project object.** Full MVP lifecycle for computational materials; hypothesis→simulation loop with ML potentials; 1,000 weekly-active researchers; hydrogen-storage lighthouse results (a lab publishes a paper where the acknowledgments mention us).

**Year 2 — the lab OS.** Multiplayer projects, group memory (shared graphs across a PI's projects), advisor dashboards, second and third domain packs (computational chemistry, ML research), plugin SDK public, managed simulation compute (our first compute-margin revenue).

**Year 3 — the research network.** Cross-project knowledge federation *within* institutions; template marketplace (published workflows as reusable protocols); AI-assisted writing/reviewing built on the project graph (a manuscript draft where every sentence is backed by a graph node); reproducibility badge — "this paper's full lineage is inspectable in ResearchOS" — pitched to journals.

**Year 5+ — the substrate.** ResearchOS project objects become citable artifacts (DOIs for project graphs); funding agencies accept ResearchOS lineage as data-management-plan compliance; multi-agent orchestration matures into "overnight research ops" (the system runs the *approved* experiment queue, triages results, prepares the morning briefing — automation of execution, never of judgment); domain packs exist for wet-lab bio (via LIMS partnerships), drug discovery, and mechanical engineering.

**What could kill us (pre-mortem, written now so we recognize it later):**
1. We build a beautiful skeleton nobody inhabits because the *literature extraction quality* isn't good enough to trust — stage 1 quality gates everything. → Mitigation: over-invest in extraction eval from day one (Part 4.12).
2. Workspace sprawl: we replicate the fragmentation problem *inside* the app with 11 disconnected tabs. → Mitigation: ruthless object-model unification (every workspace is a *view over the same graph*, Part 3 preamble).
3. We drown in domain-pack maintenance. → Mitigation: plugin SDK + community ownership of packs, like VS Code language extensions.
4. Scientists use us for literature and leave before the lifecycle payoff. → Mitigation: make hypothesis/experiment stages deliver value within week one (templates, ML-potential quick runs), not month six.
