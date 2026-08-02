"""The self-healing loop (PRD §6.4) — the actual novel part of this project.

There is no special "fix" function. `generate_code` is called again with the
conversation extended by one message: the traceback. The model reads its own
mistake in context and corrects it, exactly the way you'd hand a junior engineer
a stack trace.

Capped at MAX_ATTEMPTS because an unbounded autonomous retry loop is a real cost
and liveness risk, not just a demo nicety.
"""

from backend import config
from backend.agent import generate_code, repair_prompt
from backend.executor import run_code
from backend.schema_inspector import build_naive_profile, build_schema_profile


def answer_question(question: str, db) -> dict:
    """Generate -> execute -> on failure, feed the error back and retry.

    Returns the executor's payload plus an `attempts` list, so the UI can show
    the recovery happening rather than just the final answer.
    """
    if config.NAIVE_PROMPT:
        schema_text = build_naive_profile(db)
    else:
        schema_text, _ = build_schema_profile(db)

    messages = None
    attempts = []

    for n in range(1, config.MAX_ATTEMPTS + 1):
        code, messages = generate_code(question, schema_text, messages)
        outcome = run_code(code, db)

        attempts.append({
            "n": n,
            "code": code,
            "ok": outcome["ok"],
            "error": outcome.get("error"),
        })

        if outcome["ok"]:
            return {**outcome, "attempts": attempts}

        # The repair: same generator, same conversation, one more turn.
        messages = messages + [{"role": "user", "content": repair_prompt(outcome["error"])}]

    return {
        "ok": False,
        "error": (
            f"Gave up after {config.MAX_ATTEMPTS} attempts. Last traceback:\n\n"
            f"{attempts[-1]['error']}"
        ),
        "attempts": attempts,
    }
