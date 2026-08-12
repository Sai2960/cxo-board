import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cxo.orchestrator import run_board_round, Turn
from cxo.personas import ALL_PERSONAS, CFO, CMO


def fake_complete(system_prompt: str, user_prompt: str) -> str:
    """Deterministic stand-in for the LLM: echoes which persona spoke and
    whether it's reacting to others, so we can assert on structure without
    hitting the real API."""
    # crude way to recover "who am I" from the system prompt for the fake
    for p in ALL_PERSONAS:
        if p.system_prompt == system_prompt:
            reacting = "Your fellow executives just gave" in user_prompt
            return f"{p.key}-says-{'debate' if reacting else 'initial'}"
    return "unknown"


def test_round_structure_produces_ceo_plus_two_rounds_per_persona():
    personas = [CFO, CMO]
    turns = run_board_round(
        question="Our Q3 margins dropped 4 points, what should we do?",
        thread_so_far=[],
        data_context_block="(no data)",
        personas=personas,
        complete_fn=fake_complete,
    )
    # 1 CEO turn + (2 personas x round1) + (2 personas x round2)
    assert len(turns) == 1 + len(personas) * 2

    ceo_turns = [t for t in turns if t.speaker == "CEO"]
    assert len(ceo_turns) == 1
    assert ceo_turns[0].round == 0

    round1 = [t for t in turns if t.round == 1]
    round2 = [t for t in turns if t.round == 2]
    assert len(round1) == len(personas)
    assert len(round2) == len(personas)

    # round1 responses should NOT reference debate framing, round2 should
    assert all(t.content.endswith("initial") for t in round1)
    assert all(t.content.endswith("debate") for t in round2)


def test_personas_stay_distinct_across_rounds():
    turns = run_board_round(
        question="Should we cut marketing spend to protect margin?",
        thread_so_far=[],
        data_context_block="(no data)",
        personas=[CFO, CMO],
        complete_fn=fake_complete,
    )
    cfo_turns = [t for t in turns if t.persona_key == "cfo"]
    cmo_turns = [t for t in turns if t.persona_key == "cmo"]
    assert len(cfo_turns) == 2  # round1 + round2
    assert len(cmo_turns) == 2
    assert all(t.content.startswith("cfo-") for t in cfo_turns)
    assert all(t.content.startswith("cmo-") for t in cmo_turns)


def test_persona_prompts_include_named_roster_of_colleagues():
    """Regression test for a real bug: personas only knew colleagues by title
    ("the CMO"), not name, and would hallucinate a name (e.g. "Rachel") when
    asked to address someone directly. The orchestrator must inject each
    other persona's real name into every prompt."""
    captured_prompts = []

    def capturing_complete(system_prompt: str, user_prompt: str) -> str:
        captured_prompts.append(user_prompt)
        return "ok"

    run_board_round(
        question="Should we cut marketing spend?",
        thread_so_far=[],
        data_context_block="(no data)",
        personas=[CFO, CMO],
        complete_fn=capturing_complete,
    )

    # CFO's prompts (round 1 and round 2) must contain CMO's real name, and
    # vice versa, so the model never has to guess who it's talking to.
    cfo_prompts = captured_prompts[0::2]  # CFO called first in each round
    cmo_prompts = captured_prompts[1::2]
    assert all(CMO.name in p for p in cfo_prompts)
    assert all(CFO.name in p for p in cmo_prompts)


def test_thread_accumulates_across_multiple_questions():
    first_turns = run_board_round(
        "What should we do about margin?", [], "(no data)", [CFO], fake_complete
    )
    second_turns = run_board_round(
        "Follow-up: what about headcount?", first_turns, "(no data)", [CFO], fake_complete
    )
    combined = first_turns + second_turns
    assert len(combined) == len(first_turns) + len(second_turns)
    # the second round's CEO turn should be present and distinct from the first
    ceo_contents = [t.content for t in combined if t.speaker == "CEO"]
    assert ceo_contents == ["What should we do about margin?", "Follow-up: what about headcount?"]
