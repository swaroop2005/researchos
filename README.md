# ResearchOS

ResearchOS is an AI-native workspace for a connected research record: sources become quoted claims, claims become an evidence-bearing graph, and verified evidence can become hypotheses, experiments, results, and a replayable history. It is being built for the OpenAI Build Week Education track.

The MVP has five surfaces: Literature, Knowledge Graph, Hypotheses, Experiment Planner, and Research Replay. It intentionally has no chat window: AI proposes structured, cited work; the researcher verifies it.

## M0 quick start

```bash
cp .env.example .env # add OPENAI_API_KEY later, before AI milestones
docker compose up --build
```

Open `http://localhost:3000` for the five-surface shell and `http://localhost:8000/health` for the API health check. `make seed` currently discovers the supplied PDFs; M1 will ingest them into the demo project.

AI-native research workspace — OpenAI Build Week (Education track).
Design spec: docs/blueprint/. Build prompt: CODEX-PROMPT.md.
