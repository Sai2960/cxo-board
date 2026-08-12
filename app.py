"""
Virtual CXO Board -- Streamlit prototype.

Run with:  streamlit run app.py
Requires:  GROQ_API_KEY set in the environment.
"""

import streamlit as st

from cxo.personas import ALL_PERSONAS, PERSONA_BY_KEY
from cxo.orchestrator import run_board_round, Turn
from cxo.data_context import load_dataframe, build_context_block
from cxo.llm_client import complete
from cxo import storage

st.set_page_config(page_title="Virtual CXO Board", page_icon="🏛️", layout="wide")
storage.init_db()

PERSONA_COLOR = {
    "cfo": "#1f6feb",
    "cmo": "#e8590c",
    "coo": "#2f9e44",
    "cso": "#9c36b5",
}

# ---------------------------------------------------------------------------
# Sidebar: session management + data upload
# ---------------------------------------------------------------------------
st.sidebar.title("🏛️ Boardroom")

sessions = storage.list_sessions()
session_names = {s["id"]: f'{s["name"]}' for s in sessions}

new_session_name = st.sidebar.text_input("Start a new board session", placeholder="e.g. Q3 margin review")
if st.sidebar.button("➕ New session", use_container_width=True) and new_session_name.strip():
    sid = storage.create_session(new_session_name.strip())
    st.session_state["session_id"] = sid
    st.rerun()

if sessions:
    st.sidebar.markdown("---")
    st.sidebar.caption("Or resume an existing session")
    for s in sessions:
        label = f'{s["name"]}'
        if st.sidebar.button(label, key=f"resume_{s['id']}", use_container_width=True):
            st.session_state["session_id"] = s["id"]
            st.rerun()

if "session_id" not in st.session_state:
    st.title("Virtual CXO Board")
    st.write(
        "Start a new session or resume one from the sidebar. Each session is a "
        "persistent boardroom thread -- the CEO can leave and come back to it."
    )
    st.stop()

session_id = st.session_state["session_id"]

st.sidebar.markdown("---")
st.sidebar.subheader("Company data (grounding)")
uploaded = st.sidebar.file_uploader("Upload P&L / KPI data (CSV or JSON)", type=["csv", "json"])
existing_data = storage.load_session_data(session_id)

if uploaded is not None:
    raw = uploaded.getvalue()
    storage.save_session_data(session_id, uploaded.name, raw)
    st.sidebar.success(f"Loaded {uploaded.name}")
    existing_data = (uploaded.name, raw)

df = None
if existing_data:
    fname, raw = existing_data
    try:
        df = load_dataframe(raw, fname)
        st.sidebar.caption(f"Using: {fname} ({len(df)} rows)")
        with st.sidebar.expander("Preview data"):
            st.dataframe(df, use_container_width=True)
    except Exception as e:
        st.sidebar.error(f"Couldn't parse {fname}: {e}")

data_context_block = build_context_block(df)

st.sidebar.markdown("---")
st.sidebar.subheader("Board members")
selected_keys = []
for p in ALL_PERSONAS:
    checked = st.sidebar.checkbox(f"{p.emoji} {p.name} -- {p.title}", value=True, key=f"chk_{p.key}")
    if checked:
        selected_keys.append(p.key)
selected_personas = [PERSONA_BY_KEY[k] for k in selected_keys]

# ---------------------------------------------------------------------------
# Main: conversation thread
# ---------------------------------------------------------------------------
st.title("Virtual CXO Board")
st.caption("Brainstorm with your CFO, CMO, COO and CSO. They'll debate each other before you weigh in.")

thread = storage.load_turns(session_id)

for t in thread:
    if t.speaker == "CEO":
        with st.chat_message("user"):
            st.markdown(f"**CEO:** {t.content}")
    else:
        persona = PERSONA_BY_KEY.get(t.persona_key)
        avatar = persona.emoji if persona else "🗣️"
        with st.chat_message("assistant", avatar=avatar):
            round_label = "Initial take" if t.round == 1 else "Response"
            st.markdown(f"**{t.speaker}** ({persona.title if persona else ''}) · _{round_label}_")
            st.write(t.content)

question = st.chat_input("Ask the board a question (e.g. 'Our Q3 margins dropped 4 points, what should we do?')")

if question:
    if not selected_personas:
        st.warning("Select at least one board member in the sidebar.")
        st.stop()

    with st.spinner("The board is discussing..."):
        def complete_fn(system_prompt, user_prompt):
            return complete(system_prompt, user_prompt)

        new_turns = run_board_round(
            question=question,
            thread_so_far=thread,
            data_context_block=data_context_block,
            personas=selected_personas,
            complete_fn=complete_fn,
        )
        storage.save_turns(session_id, new_turns)
    st.rerun()
