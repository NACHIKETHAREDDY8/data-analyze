import base64
import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.environ.get("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Live MongoDB Explorer", layout="wide")


@st.cache_data(ttl=5)
def fetch_health():
    try:
        r = requests.get(f"{API_URL}/health", timeout=5)
        return r.json()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"backend unreachable: {exc}"}


@st.cache_data(ttl=15)
def fetch_schema():
    try:
        r = requests.get(f"{API_URL}/schema", timeout=15)
        return r.json()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"backend unreachable: {exc}"}


health = fetch_health()
schema = fetch_schema()

with st.sidebar:
    st.header("Connection")
    if health.get("ok"):
        st.success(f"connected — {health['message']}")
    else:
        st.error(health.get("message", "not connected"))

    st.header("Collections")
    if schema.get("ok"):
        for c in schema["collections"]:
            st.write(f"**{c['name']}** — {c['doc_count']:,} docs")
    else:
        st.caption("No schema available.")

st.title("Live MongoDB Explorer")

with st.expander("Schema profile (inferred)", expanded=True):
    if schema.get("ok"):
        for c in schema["collections"]:
            st.subheader(c["name"])
            for f in c["fields"]:
                pct = f["presence_pct"]
                types_str = "|".join(f["types"])
                line = f"`{f['path']}`  —  {types_str}  —  {pct:.0f}%"
                if pct < 100:
                    st.markdown(f":orange[{line}]")
                else:
                    st.markdown(line)
    else:
        st.warning(schema.get("message", "Schema unavailable."))

st.divider()

question = st.text_input(
    "Ask a question",
    placeholder="e.g. Average revenue per city for the last quarter, as a bar chart.",
)
run = st.button("Run", type="primary", disabled=not health.get("ok"))

if run and question:
    with st.spinner("Writing code against the live schema, then running it…"):
        try:
            response = requests.post(f"{API_URL}/ask", json={"question": question}, timeout=180)
            if response.status_code == 429:
                answer = {"ok": False, "rate_limited": True, "error": response.json()["detail"]}
            else:
                answer = response.json()
        except Exception as exc:  # noqa: BLE001
            answer = {"ok": False, "error": f"backend unreachable: {exc}"}

    if answer.get("rate_limited"):
        st.warning(answer["error"])
        st.stop()

    attempts = answer.get("attempts", [])

    if len(attempts) > 1:
        st.warning(
            f"The first attempt crashed. The system read its own traceback and rewrote the "
            f"code — it took {len(attempts)} attempts to get an answer."
        )

    for attempt in attempts:
        icon = "✅" if attempt["ok"] else "❌"
        label = f"{icon} Attempt {attempt['n']} of {len(attempts)}"
        with st.expander(label, expanded=not attempt["ok"]):
            st.code(attempt["code"], language="python")
            if attempt["error"]:
                st.caption("This is what went back to the model:")
                st.code(attempt["error"], language="text")

    if answer.get("ok"):
        result = answer["result"]
        if result["kind"] == "table":
            st.dataframe(pd.DataFrame(result["rows"], columns=result["columns"]))
        else:
            st.metric(label="Answer", value=result["value"])

        if answer.get("chart"):
            st.image(base64.b64decode(answer["chart"]))
    else:
        st.error("The repair loop ran out of attempts without producing an answer.")
        st.code(answer.get("error", "unknown error"), language="text")
elif not question:
    if schema.get("ok") and schema.get("collections"):
        names = ", ".join(f"`{c['name']}`" for c in schema["collections"])
        st.info(f"The connection above is live and reads {names} in real time. Nothing answers questions yet.")
    else:
        st.info("Connect this to a MongoDB database to see its inferred schema above.")
