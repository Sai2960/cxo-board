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

**Two failures I found and fixed during testing.** Manual testing surfaced two concrete
grounding/reliability bugs, not just theoretical risks. First, personas would sometimes
invent a colleague's name when asked to address them directly, because prompts only
referenced colleagues by role ("the CMO"), never by actual name — the model had to
guess, and guessed wrong (e.g. addressing the CMO as "Rachel" when the persona's real
name was Marcus). Second, personas would occasionally state a precise-looking number
(e.g. a CAC of "198.83") that did not actually appear anywhere in the uploaded data —
exactly the "plausible-sounding but ungrounded" failure mode the brief warns about,
happening despite the grounding layer technically working. I fixed both: the
orchestrator now injects an explicit, real-named roster of the other selected personas
into every prompt, and every prompt carries an explicit rule that any number cited must
appear verbatim in the data block (or be a visibly-computed combination of two numbers
that do), with an instruction to speak qualitatively instead of inventing a figure. I
also added a regression test
(`test_persona_prompts_include_named_roster_of_colleagues`) so the naming bug can't
silently reappear.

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
4. **Programmatic guardrails on numeric claims** — the current fix is a prompt-level
   instruction (see "Two failures I found and fixed" above), which reduces but doesn't
   guarantee correctness. Next step: a post-generation check that parses numbers out of
   each response and verifies they actually appear in the grounding data, flagging or
   regenerating any response that fails.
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