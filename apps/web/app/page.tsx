"use client";

import { useState } from "react";

const surfaces = [
  ["Literature", "Papers and verified claims"],
  ["Knowledge Graph", "Evidence-connected concepts"],
  ["Hypotheses", "Claims for and against"],
  ["Experiment Planner", "Run and compare results"],
  ["Research Replay", "Rebuild project reasoning"],
] as const;

export default function ResearchOS() {
  const [active, setActive] = useState<(typeof surfaces)[number][0]>("Literature");
  const detail = surfaces.find(([name]) => name === active)?.[1];

  return (
    <main className="shell">
      <aside className="rail">
        <div className="brand"><span className="brand-mark">R</span><span>ResearchOS</span></div>
        <p className="project-label">DEMO PROJECT</p>
        <h2>Hydrogen storage</h2>
        <nav aria-label="Research surfaces">
          {surfaces.map(([name, hint], index) => (
            <button className={active === name ? "nav-item active" : "nav-item"} key={name} onClick={() => setActive(name)}>
              <span className="nav-number">0{index + 1}</span><span><b>{name}</b><small>{hint}</small></span>
            </button>
          ))}
        </nav>
        <div className="rail-foot">AI proposes<br />You verify</div>
      </aside>
      <section className="workspace">
        <header><div><p className="eyebrow">PROJECT / HYDROGEN STORAGE</p><h1>{active}</h1><p>{detail}</p></div><span className="status"><i /> System ready</span></header>
        <div className="empty-state">
          <div className="empty-icon">{active === "Literature" ? "⌁" : active === "Knowledge Graph" ? "◌" : active === "Hypotheses" ? "✦" : active === "Experiment Planner" ? "⌘" : "↺"}</div>
          <p className="eyebrow">M0 / SHELL READY</p>
          <h2>{active === "Literature" ? "Your library begins with evidence." : `${active} is connected, not separate.`}</h2>
          <p>{active === "Literature" ? "Upload a PDF or fetch an arXiv paper. Claims will appear beside the exact passages that support them." : "This surface will render from the same project record as the literature, claims, graph, plans, and events."}</p>
          {active === "Literature" && <button className="primary" disabled>Upload papers <span>coming in M1</span></button>}
        </div>
      </section>
    </main>
  );
}
