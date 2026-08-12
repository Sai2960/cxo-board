# Design Write-up — Virtual CXO Board

## How I modeled the personas and their interactions

**Isolated calls, shared context.** Each persona (CFO, CMO, COO, CSO) is a separate,
stateless LLM call with its own system prompt encoding role, priorities, and speaking
style. I deliberately avoided one mega-prompt asking a single model call to "play all
four" — in practice that collapses into one voice with different labels, which defeats
the point of the assignment (realistic, distinct disagreement). Isolation is what keeps
the CFO sounding like the CFO in message 40 of a session, not just message 1.

What *is* shared is context: every persona call receives the same data-grounding block
and the full conversation transcript so far (including what colleagues just said). This
gives them a common "shared reality" to reason from and disagree about, without letting
their internal reasoning bleed into each other's voice.

**Two-round orchestration per question.** Round 1: every selected persona gives an
independent initial take, *without* seeing each other's Round 1 answers — this avoids
anchoring, where whichever exec "speaks" first in the prompt order silently steers
everyone else. Round 2: each persona sees all Round 1 answers and is explicitly
instructed to engage with them — agree, disagree, or build, naming colleagues directly.
This is where the CFO-vs-CMO tension the assignment asks for actually shows up, because
it's structurally forced rather than hoped for.

**Persistent, accumulating thread.** Every question's Round 1 sees the *entire* prior
thread (past questions, past debates), so the board's positions stay consistent across
a session — the CFO who argued for cost discipline in message 3 doesn't casually
reverse in message 12 without acknowledging it.

## Grounding & reliability

Uploaded P&L/KPI data (CSV/JSON) is converted into a compact, deterministic text
summary (columns, aggregate stats, full or recent rows) and injected into *every*
persona prompt, not just referenced generically. This is intentionally not a
vector-search/RAG pipeline — for a single P&L sheet, deterministic summarization is
simpler, cheaper, and fully auditable (you can see exactly what numbers the model saw).
When no data is uploaded, personas are explicitly instructed to flag that their advice
is ungrounded rather than bluffing a specific number — this was a deliberate choice to
reduce the "plausible-sounding but fabricated" failure mode named in the brief.

## What I left out, and why

No auth, no polish, no multi-agent "framework" (LangGraph/CrewAI/etc.) — the brief
explicitly de-prioritizes these, and a hand-rolled orchestrator is easier to reason
about and test for a prototype of this size. Persona *selection* per question is a
manual checkbox in this version rather than automatic routing, because a naive
keyword router would be worse than just letting the CEO pick, and a good router is
itself a small ML problem better tackled in v2 with real usage data.

## Extending toward production

1. **Smarter persona routing** — classify which execs a question actually needs
   (a finance-only question doesn't need a full 4-person round) using a cheap
   classifier call, with the CEO able to override.
2. **Real grounding at scale** — swap the deterministic CSV summary for retrieval
   (embeddings over a data room: financial systems, CRM exports, market reports) once
   inputs exceed what fits in a prompt.
3. **Streaming + parallel persona calls** — Round 1 calls are independent and could run
   concurrently instead of sequentially, cutting latency ~4x.
4. **Guardrails on numeric claims** — validate that any number a persona cites actually
   appears in the grounding data, to catch hallucinated figures before they reach the CEO.
5. **Multi-user auth + per-org data isolation** — required before this touches real
   company data.
6. **Persona memory/config** — let an org customize personas (add a CTO/CRO, adjust
   priorities) without code changes — currently a one-line addition to `personas.py`.

## Assumptions

- Mock/sample P&L data is acceptable per the brief; `sample_data/sample_pl.csv` is
  fabricated for demo purposes.
- A four-persona default board (CFO/CMO/COO/CSO) covers the brief's core ask; adding a
  CTO or CRO is a one-line change (`personas.py` + one checkbox) if a company's board
  composition differs.
- Single-user, local-first prototype is acceptable, matching "please don't spend time
  on auth, polish, or infra."
