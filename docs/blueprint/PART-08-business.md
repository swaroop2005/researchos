# PART 8 — Business

> Owner: CEO + PM
> Framing honesty: this is a patient-capital business. Research tools monetize slowly and compound hard (Overleaf, GitHub, Benchling all took 4+ years to revenue escape velocity). The plan below optimizes for *distribution now, revenue at the lab boundary, enterprise at year 2+* — and says so to investors rather than pretending academia pays like SaaS.

## 8.1 Business model

Open-core-ish SaaS with three revenue engines, sequenced:

1. **Seats (labs → industry):** free individual tier as distribution; paid tiers at the *lab* boundary (the PI's grant card) and the *company* boundary (procurement).
2. **Compute margin (year 2):** managed simulation execution (our workers, bigger than free-tier limits; eventually managed cloud HPC). Researchers already pay for compute; routing it through the tool that *plans and records* the compute is natural attach. Margin target 30–40% over cloud cost.
3. **Content/ecosystem (year 3):** premium domain packs (patent sources, pre-built field graphs), marketplace rev-share on third-party packs.

## 8.2 Pricing

| Tier | Price | Includes | Fence |
|---|---|---|---|
| **Student/Free** | $0 | 3 active projects, full lifecycle, local-ase compute quota (200 core-min/mo), community support | Quotas; single-user projects |
| **Researcher Pro** | $19/mo (edu) / $39/mo | Unlimited projects, 10× compute quota, priority AI tier, Zotero sync, exports | Individual only |
| **Lab** | $99/mo per 5 seats + $15/seat beyond | Multiplayer projects, advisor role + approvals, lab memory, group dashboard, admin | The PI features live ONLY here — the group dashboard is the paywall |
| **Enterprise** | from $30k/yr | SSO/SAML, VPC/single-tenant deploy, patents pack, audit exports, DPA/security review, support SLA | Compliance features |

Pricing logic: free tier must be genuinely research-complete (crippled free tiers kill academic word-of-mouth, our only real acquisition channel); the *collaboration and oversight* features monetize because they map to who holds budget (PIs, directors), not to who uses the tool most (students). Compute quotas are the natural usage-based lever that scales price with value without metering intelligence (per-token pricing of AI features reads as taxation and suppresses the verification-heavy behavior we *want*).

## 8.3 Go-to-market

**Phase 1 (months 0–9): bottom-up wedge in one community.** Hydrogen storage / energy materials: a tight, conference-connected community (~30k researchers, MRS/ECS/Gordon conferences, active Twitter/Bluesky matsci corner). Motions: hackathon → launch demo video (the lifecycle demo is inherently viral-shaped for research Twitter); 10 design-partner groups (2 already implied by advisor network — recruit via cold email showing *their own papers* extracted into a graph — the demo that sells itself); publish our extraction golden set + benchmark as a credibility artifact; workshop talks at MRS. Success metric: 25 weekly-active *complete-lifecycle* projects (not signups — projects that reach a hypothesis).

**Phase 2 (9–24): lab expansion + education channel.** Convert design-partner groups to Lab tier; course pilots (below); second domain pack broadens the funnel (comp chem or ML research — ML research is tempting: enormous community, zero simulation-adapter work since experiments are training runs, and reviewers-of-our-own-tool live there).

**Phase 3 (24+): enterprise + institutions.** Industrial energy/materials R&D (hydrogen economy tailwind: every automaker and energy major has a storage program); national labs; library-budget institutional licenses once usage inside a university is undeniable.

## 8.4 Customer acquisition (tactics, priced)

- Content: "state of hydrogen storage research, auto-mapped" interactive graph as marketing artifact (CAC ≈ engineering time we'd spend anyway on the field-graph feature).
- Community: Discord for design partners; office-hours-as-user-research.
- Academic incentive design: citation/acknowledgment nudge in exports ("analysis performed in ResearchOS") — the academic version of "sent from iPhone"; referral = extra compute quota (students respond to compute like startups respond to credits).
- Conference demos > ads. Paid acquisition ~$0 until year 2; this market punishes ads and rewards peer proof.

## 8.5 University adoption

Sequence: student (free, self-serve) → lab (PI card, $99, no procurement) → department/course → institution (library license, 6-figure, 12-month cycle). Course adoption is the accelerant: a "research methods" course using ResearchOS = 40 trained users/semester with a professor as champion. Deliverables needed: instructor dashboard (assignment = project template; rubric = lifecycle completion + verification quality), FERPA posture, syllabus kit. Priced free for courses (it's acquisition, not revenue). Institutional objections to pre-answer: data ownership (exportable, always), academic-integrity fears (our verification-gated design is the *counter-measure* — sell it as such), IT security review (SOC 2 by then).

## 8.6 Research lab adoption

The Lab tier lands when ≥3 members feel individual value and the PI sees one artifact: the **group dashboard + inherited memory** demo ("your next student starts with your lab's dead-end list"). Champion path: the Marcus-persona senior student demos to group meeting (we provide the deck inside the product: "present this project" mode — a feature that exists to sell for us). Land: $99–300/mo. Expand: compute + more seats. Retention moat: the lab's accumulated graph/memory — switching cost measured in person-years of context, honestly disclosed and honestly exportable (the moat is *convenience of the living system*, not data hostage; this stance is both ethical and, with academics, commercially smarter).

## 8.7 Enterprise roadmap

Year 2+: single-tenant deploy (architecture already permits, 5.15), SSO, patents connector, audit export, DPA; land via hydrogen/battery/catalysis R&D teams (the domain pack is already theirs); pilot playbook: 90-day, 10-seat, $15–25k, success = one stage-gate review presented from ResearchOS lineage. Enterprise is deliberately *not* allowed to bend the roadmap before month 18 — two personas served badly is the death pattern for horizontal tools, and the academic wedge is what makes the enterprise product credible.

## 8.8 The uncomfortable numbers (stated, not hidden)

Year-1 revenue is approximately $0 by design; year-2 plausible: 150 labs × $1.5k + 3 enterprise pilots ≈ $300k ARR; year-3 target $2–3M ARR with compute margin starting to layer. The fundable story is usage growth + retention + the memory moat, not early revenue. If a seed investor needs year-1 revenue, they are the wrong investor for this category — Benchling's early years are the comp to show them.
