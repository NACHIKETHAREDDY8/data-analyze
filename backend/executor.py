"""Runs generated code for real and captures whatever it produces (PRD §6.3).

The crash is the point. When generated code fails, this returns the full
traceback as a string rather than raising — that traceback is the input to
Day 2's repair loop.
"""

import base64
import io
import traceback

import matplotlib

matplotlib.use("Agg")  # no GUI backend — we render straight to PNG

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402


def _figure_to_png(fig) -> str:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", bbox_inches="tight", dpi=110)
    plt.close(fig)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def _result_to_payload(result):
    """Shapes `result` into something JSON-serialisable for the UI."""
    if isinstance(result, pd.DataFrame):
        return {"kind": "table", "columns": list(map(str, result.columns)),
                "rows": result.head(200).astype(object).where(pd.notna(result.head(200)), None).values.tolist()}
    if isinstance(result, pd.Series):
        frame = result.reset_index()
        frame.columns = [str(c) for c in frame.columns]
        return {"kind": "table", "columns": list(frame.columns),
                "rows": frame.head(200).astype(object).where(pd.notna(frame.head(200)), None).values.tolist()}
    return {"kind": "scalar", "value": str(result)}


def run_code(code: str, db) -> dict:
    """Executes `code` with `db`, `pd`, `np`, `plt` in scope.

    Returns {"ok": True, "result": ..., "chart": ...} on success, or
    {"ok": False, "error": "<traceback>"} on failure. Never raises.
    """
    namespace = {"db": db, "pd": pd, "np": np, "plt": plt}

    try:
        exec(code, namespace)  # noqa: S102 - executing generated code is the whole point
    except Exception:  # noqa: BLE001 - the traceback is the product, not a problem
        return {"ok": False, "error": traceback.format_exc()}

    if "result" not in namespace:
        return {"ok": False, "error": "NameError: the code never assigned a variable named 'result'."}

    payload = {"ok": True, "result": _result_to_payload(namespace["result"])}

    fig = namespace.get("fig")
    if fig is not None:
        payload["chart"] = _figure_to_png(fig)

    return payload
