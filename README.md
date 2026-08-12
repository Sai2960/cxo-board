# Virtual CXO Board

A prototype AI "boardroom in a box": four distinct C-suite personas (CFO, CMO, COO,
CSO) that a CEO can brainstorm with. They give independent initial takes, then
debate each other — including realistic disagreement — before the CEO weighs in.
Responses are grounded in real P&L/KPI data uploaded for the session.

Built for the AI-Powered Virtual CXO Board hiring assignment. See
[`DESIGN_WRITEUP.md`](./DESIGN_WRITEUP.md) for architecture and trade-off reasoning.

## Quick start

```bash
git clone <this-repo-url>
cd cxo-board
python -m venv venv && source venv/bin/activate     # optional but recommended
pip install -r requirements.txt

export GROQ_API_KEY=gsk_...                           # required
# optional: override the model (defaults to llama-3.3-70b-versatile)
export GROQ_MODEL=llama-3.3-70b-versatile

streamlit run app.py
```

Then in the app:
1. Create a new session in the sidebar (e.g. "Q3 margin review").
2. Upload `sample_data/sample_pl.csv` (or your own P&L/KPI CSV or JSON) so the
   board grounds its advice in real numbers.
3. Ask a question in the chat box, e.g.:
   *"Our Q3 margins dropped 4 points, what should we do?"*
4. Watch each exec give an initial take, then debate each other, before you
   (the CEO) respond or ask a follow-up.
5. Leave and come back any time — sessions persist in `cxo_board.db` (SQLite).

## Run the tests

```bash
pytest tests/ -v
```

Tests use a mocked LLM (no API key required) to verify orchestration structure
(round counts, persona isolation, thread accumulation) and the data-grounding
layer (CSV/JSON parsing, summarization, missing-data handling).

## Project layout

```
app.py                    Streamlit UI (chat interface, session/data management)
cxo/
  personas.py              The 4 persona definitions (system prompts, voice)
  orchestrator.py           Two-round discussion logic (initial takes -> debate)
  data_context.py           CSV/JSON -> grounding summary for persona prompts
  llm_client.py              Groq API wrapper
  storage.py                  SQLite persistence for sessions/threads
sample_data/sample_pl.csv Example P&L/KPI data to try the grounding feature
tests/                     Orchestrator + data-context tests (mocked LLM)
DESIGN_WRITEUP.md          1-page design write-up (required deliverable)
```

## Known limitations (prototype scope)

- No auth — out of scope per the assignment brief.
- Persona selection for a given question is manual (checkboxes), not automatic
  routing based on question content — see write-up for the production plan.
- SQLite + local file storage only; not multi-user safe as written.
- Data grounding uses a deterministic summary (no vector search/RAG) — fine
  for a single P&L file, would need retrieval for larger data rooms.
