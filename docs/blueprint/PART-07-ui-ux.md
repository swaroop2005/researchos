# PART 7 — UI / UX Specification

> Owner: Senior Product Designer
> North star: the product should *feel* like Linear (speed, keyboard, density done calmly) and *read* like a well-kept lab notebook (provenance, restraint, zero AI-glitter). Scientists distrust visual hype in exact proportion to how much a tool needs their trust.

## 7.1 Design language

- **Type:** Inter for UI; JetBrains Mono for identifiers, values, and code; serif (Source Serif) reserved for reading surfaces (PDF-adjacent panes, findings). Type scale 12/13/14/16/20/24; body 14. Numbers in claims/results always tabular-lining.
- **Color:** near-neutral slate UI; one brand accent (deep teal) used *only* for primary actions and focus; semantic hues held sacred — green=verified, amber=proposed/unverified, red=conflict/failed, violet=agent-created, grey-dash=speculation. These five meanings never get reused decoratively anywhere, ever; the status colors ARE the interface's epistemology.
- **Dark and light themes** from day one (scientists live in dark IDEs; PDFs demand light reading — theme follows OS, per-surface override on reader pane).
- **Density:** compact by default (this is a pro tool), comfortable toggle. 8px spacing grid; cards over tables only when objects have heterogeneous fields.
- **Provenance as ornament:** the signature visual motif is the *evidence chip* — a small pill `[C-112]`/`[R-41]`/`[Pinkerton 2005]` that appears inside any AI text, hover = snippet preview, click = navigate. It appears everywhere, renders identically everywhere, and is the brand more than the logo is.
- **AI presence styling:** agent-created content gets the violet left-border + agent glyph, *not* sparkle emoji or gradient shimmer. AI is a colleague's draft, visually — a thing to review, not magic to admire.

## 7.2 Navigation & app shell

- **Left rail (64px, icons+tooltips; expandable to 220px):** Dashboard, Literature, Extraction, Graph, Gaps, Hypotheses, Planner, Runs, Results, Timeline, Memory — lifecycle order top-to-bottom; badge dots for pending human actions (amber count on Extraction = unverified claims, etc.). The rail is the lifecycle rendered as furniture.
- **Top bar:** project switcher (⌘P), omnisearch (⌘K), job/agent activity indicator (spinner cluster → drawer of running jobs), user menu.
- **Right context panel** (per-workspace, collapsible ⌘\\): inspectors, comments, AI drafts — the "assistant surface" is always a *panel about the selected object*, never a floating chat bubble.
- **Keyboard:** J/K move, V/R/E verify/reject/edit, ⌘Enter primary action, G then L/G/H… go-to-workspace chords, ? overlay. Verification queue must be fully keyboard-drivable — measured target: 100 claims triaged in <10 min.

## 7.3 Screen-by-screen

Every workspace's layout was specified in its Part 3 wireframe section; this section adds the states and the interaction fabric. Per screen: **empty / loading / error / ideal**.

1. **Project creation:** modal, 3 fields (name, domain pack select — "Hydrogen Storage Materials" preselected, research question textarea with 2 example placeholders). No wizard; the dashboard's empty state IS the wizard.
2. **Dashboard:** Empty → lifecycle strip all-grey with stage-1 pulsing, single CTA "Search literature", short "how ResearchOS works" inline diagram (dismissable, never modal). Loading → skeleton tiles (no spinners on navigation, skeletons everywhere, 150ms delay before showing). Error → per-card degradation, never full-page.
3. **Literature search:** Empty → search bar focused, project question pre-filled as suggestion chip. Loading → per-source status chips animate; results stream in (perceived speed: first result <2s). Error → failed source chip with retry, other sources unaffected. Ideal → keyboard triage flow; include action gives a small "+1 library" flip animation (the only allowed micro-delight in the app).
4. **Library/reader:** two-pane; reader remembers scroll per paper; extraction highlights toggle (H).
5. **Extraction verification:** the app's most-designed screen. Card centered, span highlighted in reader pane simultaneously — eye path is claim→span→claim, so the two are vertically aligned. Verify = green flash + auto-advance (120ms — fast enough to feel like flow, slow enough to register). Edit opens inline (no modal). Progress bar top. Empty → "no claims pending; extract from N ready sources" CTA. Error (extraction job failed) → honest card: what failed, trace link, retry, "extract manually" link.
6. **Graph:** Empty → grey canvas with ghost graph sketch + "verify claims to grow" copy. Loading → nodes fade in as physics settles (cap 800ms then freeze layout). Selection → inspector slides; canvas dims non-neighborhood. Table toggle always visible (escape hatch from hairballs).
7. **Gaps board:** columns as specified; confirm-without-novelty-check shows amber inline warning (not blocking). Dismissal requires reason (one line, enforced — it feeds memory).
8. **Hypothesis composer:** form sections collapse; AI-draft button per section shows diff-style insertion (violet, accept/reject per paragraph) — the Cursor-tab-accept feel, in prose.
9. **Planner:** parameter table with source-of-value chips (template/AI/human); editing an AI value flips chip to human instantly (ownership made visible).
10. **Runs:** log viewer follows tail with sticky-scroll (user scroll-up pins); status chips animate queued→running; failed rows expand failure card inline.
11. **Results:** plots render <500ms from cached data; overlay toggles animate series in; every plot's caption auto-writes its lineage line (uneditable — honesty is not a setting).
12. **Timeline:** heat-strip + feed; agent events collapsed by default under "n agent actions" expanders.
13. **Memory:** inbox cards with approve (⌘Enter) / edit / dismiss; usage counts as quiet grey text.

## 7.4 Interaction patterns (global)

- **Propose→review is one reusable pattern:** violet draft block + Accept / Edit / Reject / Regenerate row. Same component for claims, gap cards, hypothesis sections, plan parameters, interpretations, memory proposals. Users learn it once; we build it once.
- **Long AI operations:** always backgrounded; button → job chip in top bar → notification on completion; user never waits on a modal spinner (jobs are 20–90s; modal waiting would be product death).
- **Undo over confirm** for everything reversible (verify/reject/dismiss all undoable 10s via toast); confirm dialogs reserved for genuinely destructive acts (delete project, revoke credential) and for the deliberate exceptions (bulk-verify acknowledgment).
- **Deep links everywhere:** every object has a stable URL; every evidence chip is a link; browser back always works (state in URL params for filters/selections).

## 7.5 Accessibility

WCAG 2.1 AA floor: full keyboard operability (already core to the design), visible focus rings (2px accent), semantic landmarks per workspace, ARIA live regions for job completions and streaming results, color-independent status (every status color pairs with an icon glyph — verified = check, proposed = dotted circle, conflict = bolt, agent = diamond), contrast ≥4.5:1 both themes, prefers-reduced-motion kills all animation (flows remain fully usable), graph canvas gets a parallel table view (the accessibility case and the power-user case coincide — build once). PDF reader inherits pdf.js a11y plus our text layer. Screen-reader pass on the verification flow specifically before beta (it's the highest-frequency interaction).

## 7.6 Voice & microcopy

Plain, precise, zero AI-mystique: "Draft 3 hypotheses from this gap" not "Generate insights (sparkle)". Agents referred to by function ("extraction found 61 candidate claims"), never anthropomorphized ("I think…" is banned in system copy). Uncertainty stated numerically where we have numbers, plainly where we don't ("no claims found about cycling stability — this may reflect your library, not the literature"). Educational popovers ("why verify?", "what makes a gap?") are one paragraph, written by us, static — pedagogy with an editor, not generated filler.
