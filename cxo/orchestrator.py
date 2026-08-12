"""
Orchestration logic for the Virtual CXO Board.

Flow per CEO question:
  Round 1 (initial takes): every selected persona responds independently to
    the CEO's question, seeing the running thread history + data grounding,
    but NOT seeing each other's Round 1 answers yet. This avoids anchoring /
    everyone converging on the first opinion voiced.
  Round 2 (debate): every selected persona now sees Round 1 from all other
    personas and is asked to react -- agree, disagree, or build -- referencing
    colleagues by name where relevant. This is where realistic disagreement
    shows up (CFO vs CMO on spend, etc).

The CEO can then reply, and the next question's Round 1 sees the full prior
thread (including debate), so context accumulates across a session.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable

from .personas import Persona, ALL_PERSONAS


@dataclass
class Turn:
    round: int          # 0 = CEO question, 1 = initial takes, 2 = debate
    speaker: str         # "CEO" or persona.name
    persona_key: str | None
    content: str


CompleteFn = Callable[[str, str], str]  # (system_prompt, user_prompt) -> response text


def _format_history(turns: list[Turn]) -> str:
    if not turns:
        return "(This is the start of the conversation.)"
    lines = []
    for t in turns:
        lines.append(f"[{t.speaker}]: {t.content}")
    return "\n".join(lines)


def _roster_block(speaking_persona: Persona, all_selected: list[Persona]) -> str:
    """Explicit real-name roster of the OTHER personas in this discussion.

    Without this, personas only know colleagues by title ("the CMO") and will
    invent a plausible-sounding but wrong name when asked to address someone
    directly (observed failure mode: fabricated names like "Rachel"/"Mark").
    """
    others = [p for p in all_selected if p.key != speaking_persona.key]
    lines = "\n".join(f"- {p.name}, {p.title}" for p in others)
    return (
        "YOUR FELLOW BOARD MEMBERS IN THIS DISCUSSION (use these exact names "
        "when addressing them -- never invent or guess a name):\n" + lines
    )


NUMERIC_GROUNDING_RULE = (
    "IMPORTANT: any number you state (revenue, margin, CAC, spend, growth rate, "
    "etc.) must appear verbatim in the DATA block above, or be a figure you "
    "explicitly compute from two numbers that do appear there (and if you "
    "compute one, show the two source numbers). Never state a precise figure "
    "you are not certain is grounded in the data -- speak qualitatively "
    "instead (e.g. 'CAC has risen this quarter') rather than inventing a "
    "specific number."
)


def run_board_round(
    question: str,
    thread_so_far: list[Turn],
    data_context_block: str,
    personas: list[Persona],
    complete_fn: CompleteFn,
) -> list[Turn]:
    """Runs one full CEO-question -> round1 -> round2 cycle. Returns the new
    turns produced (does not mutate thread_so_far)."""

    new_turns: list[Turn] = []
    ceo_turn = Turn(round=0, speaker="CEO", persona_key=None, content=question)
    new_turns.append(ceo_turn)

    history_before_round1 = thread_so_far + new_turns

    # ---- Round 1: independent initial takes ----
    round1_turns: list[Turn] = []
    for persona in personas:
        roster_block = _roster_block(persona, personas)
        user_prompt = f"""{roster_block}

{data_context_block}

CONVERSATION SO FAR:
{_format_history(history_before_round1)}

The CEO just asked the board the question above. Give your initial take, in
character, in 3-6 sentences. Ground it in the data above where relevant.
{NUMERIC_GROUNDING_RULE}"""
        response = complete_fn(persona.system_prompt, user_prompt)
        round1_turns.append(Turn(round=1, speaker=persona.name, persona_key=persona.key, content=response))

    new_turns.extend(round1_turns)
    history_before_round2 = thread_so_far + new_turns

    # ---- Round 2: cross-persona debate ----
    round2_turns: list[Turn] = []
    for persona in personas:
        others = [t for t in round1_turns if t.persona_key != persona.key]
        others_block = "\n".join(f"- {t.speaker}: {t.content}" for t in others)
        roster_block = _roster_block(persona, personas)
        user_prompt = f"""{roster_block}

{data_context_block}

CONVERSATION SO FAR:
{_format_history(history_before_round2)}

Your fellow executives just gave their initial takes on the CEO's question:
{others_block}

Now respond as yourself in 3-5 sentences: agree, disagree, or build on specific
points, naming colleagues directly (using their exact names from the roster
above) where you push back. Do not just repeat your Round 1 point -- actually
engage with what they said.
{NUMERIC_GROUNDING_RULE}"""
        response = complete_fn(persona.system_prompt, user_prompt)
        round2_turns.append(Turn(round=2, speaker=persona.name, persona_key=persona.key, content=response))

    new_turns.extend(round2_turns)
    return new_turns
