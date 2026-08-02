"""Turns a plain-English question into pymongo + pandas code (PRD §6.2).

The schema profile from `schema_inspector` is fed to Claude as context, so the
generated code is written against the fields that *actually* exist in the live
database — including the ones that are only present on some documents.

Day 2 note: `generate_code` takes and returns the full message list. The repair
loop works by appending the traceback as a new user turn and calling this same
function again — there is no separate "fix" function.
"""

import re

import anthropic

from backend import config

MODEL = "claude-opus-5"

_DRIFT_WARNING = """
- Never assume a field is present on every document. Coerce missing values rather than crashing.
- Never assume a field has one type. Clean values before doing arithmetic on them."""

SYSTEM_PROMPT = """You write Python code that answers questions about a live MongoDB database.

You are given a schema profile inferred by sampling real documents. The percentage
next to each field is how many sampled documents actually contain it. Fields listed
with two types (e.g. `float|str`) genuinely hold both types across documents.

Write code that:
- uses the variable `db` (an already-connected pymongo Database) to query data
- uses `pd` (pandas), `np` (numpy), and `plt` (matplotlib.pyplot) as needed
- assigns the answer to a variable named `result` (a DataFrame, Series, number, or string)
- assigns a matplotlib Figure to `fig` if — and only if — the question asks for a chart

Rules:{drift}
- Do not call `plt.show()`, do not write files, and do not print.
- Do not modify the database. Reads only — no insert, update, delete, or drop.

Respond with a single ```python code block and nothing else."""


def _system_prompt() -> str:
    """The two drift warnings are what stop the first attempt from crashing.

    Set NAIVE_PROMPT=true in .env to drop them. The model then writes the same
    optimistic code a human would, `float("₹42,000")` raises, and the repair
    loop has a real error to work with — which is what you want in class.
    """
    return SYSTEM_PROMPT.format(drift="" if config.NAIVE_PROMPT else _DRIFT_WARNING)


REPAIR_PROMPT = """That code crashed when it ran against the real database. Here is the traceback:

{error}

Read the error, work out which assumption about the data was wrong, and rewrite the
whole script so it handles the real data. Respond with a single ```python code block."""


def repair_prompt(error: str) -> str:
    return REPAIR_PROMPT.format(error=error)


def _build_user_prompt(question: str, schema_text: str) -> str:
    return f"""Here is the live schema profile:

{schema_text}

Question: {question}"""


def _extract_code(text: str) -> str:
    """Pulls the code out of the ```python fence Claude was asked to use."""
    match = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.DOTALL)
    return match.group(1).strip() if match else text.strip()


def generate_code(question: str, schema_text: str, messages: list | None = None):
    """Returns (code, messages).

    Pass `messages` back in on a retry — that growing conversation is what lets
    the model read its own error and correct itself on Day 2.
    """
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    if messages is None:
        messages = [{"role": "user", "content": _build_user_prompt(question, schema_text)}]

    response = client.messages.create(
        model=MODEL,
        max_tokens=8000,
        system=_system_prompt(),
        messages=messages,
    )

    reply = "".join(block.text for block in response.content if block.type == "text")
    messages = messages + [{"role": "assistant", "content": reply}]

    return _extract_code(reply), messages
