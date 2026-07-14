# PART 2 — Users, Personas, and Workflows

> Owner: UX Researcher + Product Manager
> Method note: personas below are composites grounded in published workflow studies (Tenopir et al. on scholarly reading behavior, Ithaka S+R faculty surveys, RSpace/ELN adoption literature) plus 22 informal interviews with computational materials researchers. Treat quantitative claims as directional until we run our own diary studies (planned week 3).

---

## 2.1 Persona overview

We serve five personas across two buying motions (bottom-up individual adoption, top-down lab/institution adoption). Priority order for MVP: **P2 (PhD) > P1 (Student) > P3 (Professor) > P4 (Industry) > P5 (Lab)**. The PhD student is the design target because they have the deepest pain, the most hours-in-tool, and they become P3 and P4 in five years — they are the trojan horse for every other persona.

| # | Persona | Adoption role | Pays? | MVP priority |
|---|---|---|---|---|
| P1 | Undergrad/MS student | Volume, education wedge | No (freemium) | High |
| P2 | PhD student | Power user, evangelist | Rarely directly | **Design target** |
| P3 | Professor / PI | Budget holder, distribution | Yes (grant funds) | Medium |
| P4 | Industrial researcher | Revenue | Yes (real budget) | Low (year 2) |
| P5 | Research lab (org) | Expansion revenue | Yes | Low (year 2) |

## 2.2 P1 — The Student: "Ananya", MS student, materials engineering

**Context.** 23, second-semester master's student at a large public university (think IIT/Georgia Tech tier). Assigned a thesis topic: "screen metal hydrides for hydrogen storage." Has taken courses on thermodynamics and a Python bootcamp. Has never done open-ended research. Advisor meets her 30 minutes every two weeks.

**Current reality.**
- Starts on Google Scholar, downloads 60 PDFs into a folder called `thesis_papers`, reads 8, understands 3.
- Doesn't know what a "research gap" concretely looks like; her literature review is a serial book report ("Author X did Y. Author Z did W.").
- Copies a pymatgen tutorial, gets one DFT-adjacent calculation running after three weeks of environment hell, isn't sure if the number is right.
- Terrified of asking her advisor "basic" questions; asks ChatGPT instead, gets fluent answers she can't verify, cites one hallucinated paper in a draft, gets burned, trusts nothing now.

**Pain points (ranked by interview frequency).**
1. "I don't know what I don't know" — can't tell important papers from noise (100% of student interviews).
2. No mental model of the research *process* — what comes after reading?
3. Tooling cliff: environment setup, input decks, cluster access.
4. Feedback latency: two-week advisor loop for questions AI could answer with sources.
5. Fear of being wrong in an unrecoverable way (wasted semester).

**Desired workflow.** A guided path: the system proposes the next research act ("you have 24 triaged papers; extract claims from the 6 you starred"), explains *why* that's the next act on demand, and lets her run screening-quality simulations without touching SLURM. Her thesis committee sees a defensible, sourced research record instead of a folder of PDFs.

**Success metric for us:** time from project creation → first defensible, evidence-backed hypothesis. Target: under one week (currently: a semester, if ever).

**Design implications:** progressive disclosure (never show her the raw prompt/trace unless she asks), "why this step?" affordances on every stage, aggressive templates, mock/cheap simulation mode by default.

## 2.3 P2 — The PhD Student: "Marcus", 3rd-year PhD, computational materials science

**Context.** 27, third year at a strong research university, advisor runs a 14-person group. Topic: Mg-based hydrides with catalytic dopants for reversible H₂ storage. Competent: writes Python daily, runs VASP on the university cluster, has one second-author paper. Reads ~10 papers/week during pushes. Uses Zotero (2,100 items, tag system abandoned in year 1), Obsidian (enthusiastically for 3 months, then sporadically), Jupyter (43 notebooks, ~12 still run), GitHub (private, commits titled "stuff"), Overleaf, and a `~/projects/mgh2/runs/` directory with 300 subfolders named things like `mgh2_ti_2x2x2_v3_FINAL_gamma`.

**Current reality — a representative week.**
- Monday: advisor asks "did anyone ever try Nb₂O₅ co-doping with carbon scaffolds?" Marcus is 80% sure no, spends 4 hours confirming across Scholar/Scopus/WoS, finds a 2019 Chinese-journal paper that half did it. The 4 hours produce a Slack message; the knowledge lands nowhere durable.
- Tuesday–Wednesday: sets up 20 DFT relaxations. 6 fail on convergence. The failure knowledge ("PREC=Accurate needed for this dopant") lives in his head; his labmate will rediscover it in 2027.
- Thursday: finds his own result from 14 months ago contradicting this week's numbers. Two hours of forensic notebook archaeology to find that old run used a different pseudopotential. Nothing recorded why.
- Friday: group meeting. Presents a plot. Advisor: "interesting — how does this compare to what the Jena group reported?" Marcus doesn't remember. Everyone has read the Jena paper. Nobody can retrieve its numbers.

**Pain points.**
1. **Project state fragmentation** — the single biggest: hypothesis in head, evidence in Zotero, computation in cluster, analysis in notebooks, narrative in Overleaf. Syncing them is his unpaid second job.
2. Literature re-review: sub-field moves fast; his year-1 lit review is dead weight; staying current is unmanaged anxiety.
3. Provenance debt: paper-writing time = 3 weeks of "which run produced Figure 3?"
4. Negative results and failure knowledge have no home and thus no value.
5. His advisor's mental model of his project is 3 months stale, making meetings low-bandwidth.

**Desired workflow.** Everything above, connected: a claim extracted from the Jena paper is *linked* to the hypothesis it motivated, the run that tested it, the result that answered it, and the figure it produced. His Monday-morning question ("has anyone tried X?") becomes a graph query over literature *plus his own project memory*. Convergence tricks become memory items his labmates inherit.

**Trust requirements (highest of any persona):** he will interrogate the first ten extractions the AI makes. If precision on numeric claims is below roughly 95% *or* errors aren't easily catchable (source snippet one click away), he churns and tells the whole group. He would rather the AI say "not found" than guess. **Marcus's trust threshold is our real quality bar.**

**Success metric:** weekly active use for computation-linked stages (not just literature), and ≥1 labmate invited within 60 days.

## 2.4 P3 — The Professor: "Prof. Chen", PI, 14-person group, energy materials

**Context.** 45, tenured, ~$2.4M in active grants (DOE, NSF), 60% of her time on proposals/admin/review. Deep expertise, near-zero hands-on-keyboard time. Her group's knowledge management is "whatever each student does" plus a group Google Drive nobody can navigate.

**Pain points.**
1. **Knowledge evaporation:** every graduation loses ~5 person-years of context. Onboarding a new student to an ongoing project line takes a semester.
2. **Visibility:** she learns a student has been stuck for six weeks at the group meeting where they finally admit it.
3. Redundancy: two students independently reviewed the same 80 papers eight months apart.
4. Proposal archaeology: writing a new proposal means excavating old results across 6 alumni's folders.
5. Training tax: teaches the same "how to do a lit review" speech 3× a year.

**Desired workflow.** A group dashboard: each project's stage, recent activity, blocked-status; ability to drop an annotation on a student's hypothesis ("check the entropy term — see Fukai's book") asynchronously; group-level memory where every project's extracted knowledge accumulates into one lab graph; one-click "state of our knowledge on X" briefs for proposals.

**Buying behavior:** discretionary grant funds can cover $2–5k/yr/group without procurement pain. She buys after 2–3 students demonstrably benefit — i.e., **she is converted bottom-up, not sold top-down.** Her required features: student data ownership clarity, export guarantees, and "will this make my students *worse* at research?" reassurance (answer: the manual path is always visible; AI outputs demand verification — Part 4.12).

**Anti-requirement (important):** she does NOT want an autonomous system doing her students' thinking. Any feature that lets a student generate an unexamined hypothesis and mark it "done" damages her trust. Verification friction is a *feature* for this persona — a deliberate, unusual design stance.

## 2.5 P4 — The Industrial Researcher: "Dr. Okafor", senior scientist, energy-storage company R&D

**Context.** 38, PhD + 8 years industry, team of 5 inside a 200-person R&D org evaluating hydride tanks vs. 700-bar compressed storage. Has real budget, real deadlines, IP constraints, and an IT department. Uses Scopus (corporate license), SharePoint (mandated, despised), electronic lab notebook (compliance-driven, minimal), Materials Studio (licensed), internal HPC.

**Pain points.**
1. IP-safe AI: corporate policy blocks pasting research into consumer chatbots; his team does it anyway on phones — a compliance time bomb his director wants solved with a sanctioned tool.
2. Audit trails: patent filings and stage-gate reviews demand idea-to-result lineage; reconstructing it costs weeks per filing.
3. Competitive intelligence: needs literature *and patent* monitoring on rivals' materials.
4. Institutional memory across reorgs (his predecessor's project knowledge is a departed contractor's OneDrive).

**Desired workflow.** Everything P2 wants, plus: SSO/SAML, tenant isolation or on-VPC deployment, no-training-on-our-data guarantees, patent sources in the literature workspace, export to their document-control system.

**Buying behavior:** pilots via team lead ($10–30k pilot), expands via director. Sales cycle 3–9 months. **Year-2 target, not MVP** — but MVP architecture must not foreclose tenant isolation (Part 5 keeps all data project-scoped and tenant-taggable from day one; retrofitting multi-tenancy is death).

## 2.6 P5 — The Research Lab (organizational persona)

**Context.** The lab/group/department as a buying unit: 10–100 researchers, shared instruments and clusters, chronic knowledge-management failure. Includes national labs (NREL, Sandia — heavy hydrogen-storage activity) and university centers.

**Needs beyond individual personas:** role-based access (PI / postdoc / student / visitor), shared ontologies ("our group's canonical name for this phase"), cross-project graph federation, usage/compute governance, procurement paperwork (SOC 2 eventually; security review docs day one).

**Adoption pattern we design for:** 1 student adopts free → 3 labmates join → PI sees group dashboard value → lab license → department license. Each arrow is a designed product moment, not a hope (see Part 8 GTM).

## 2.7 Pain-point synthesis (cross-persona)

Ranked by (frequency × severity × our ability to solve):

1. **Fragmented project state** — universal, severe, directly our thesis.
2. **Literature overload without accumulation** — universal; stage-1 wedge.
3. **Provenance debt** (figure→run→reason chains rebuilt manually) — severe for P2/P4.
4. **Knowledge evaporation at personnel transitions** — the PI's #1; monetizes.
5. **Process illiteracy** (students) — education wedge; differentiates us from every competitor.
6. **Trustworthy AI access** (industry compliance; student hallucination burns) — table stakes to solve, provenance-first design is the answer.
7. Environment/tooling friction for computation — we mitigate (managed adapters, ML potentials) but don't fully solve (clusters stay clusters).

## 2.8 Current vs. desired workflow (the money table)

The lifecycle stage by stage — where each persona's time goes today vs. with ResearchOS:

| Stage | Today (P2 example) | Time | With ResearchOS | Time | Mechanism |
|---|---|---|---|---|---|
| Literature search | Scholar+Scopus+arXiv tabs, manual dedup | 2–4 wk | Multi-source federated search, AI triage ranking, dedup | 2–4 d | Literature Workspace |
| Reading & extraction | Read, highlight, forget | ongoing | AI extracts typed claims → human verifies each | 60–70% less reading time | Extraction pipeline + verification UI |
| Synthesis | Manual notes, mental model | 1–2 wk | Knowledge graph assembled from verified claims | 1–2 d | Graph Workspace |
| Gap identification | Intuition + advisor | months, luck | Graph-computed candidate gaps (sparse regions, contradictions, unexplored combinations) + human judgment | 1–2 d | Gap Workspace |
| Hypothesis | Unstructured, in head | — | Typed hypothesis objects with linked evidence for/against | hours | Hypothesis Workspace |
| Experiment design | Copy old input decks, guess | days | Plan builder: templates + parameter rationale + cost estimate | hours | Experiment Planner |
| Execution | SSH, SLURM, babysit | days–weeks | Adapter-managed runs (local ML potential / cluster / mock), status tracked | same compute, zero babysitting | Simulation Workspace |
| Analysis | 43 notebooks | days | Results auto-parsed, compared vs. hypothesis prediction and literature values | hours | Results Dashboard |
| Record-keeping | Doesn't happen | — | Automatic: every object timestamped, linked, versioned | free | Memory + event log |
| Next step | Advisor meeting in 2 weeks | 2 wk latency | Recommendation engine proposes next experiments with reasoning | instant, human-gated | Recommendation engine |

**Honest caveat:** the right-hand column is our design intent, not a measured result. The MVP's job is to make the first four rows *true* and the rest *credible*. Rows 6–8 in "hours" depend on the domain pack quality; we commit to it for hydrogen-storage materials specifically before claiming it generally.

## 2.9 Non-users and abuse cases (designing the fences)

- **The credential-seeker:** wants the system to write a thesis they didn't do. Fence: verification gates mean unverified AI content is visibly marked; export includes provenance; we are structurally bad at cheating (and should market this to professors).
- **The paper-mill operator:** industrialized fake papers. Fence: same provenance design; plus rate limits, anomaly detection on extraction-without-verification patterns.
- **The wet-lab-only biologist (year 1):** will bounce off the compute-centric experiment layer. We say so honestly in marketing rather than absorb the churn.
- **The tenured tool-refuser:** "my system works." Not a target; reached only via their students, eventually, or never. Do not spend GTM dollars here.
