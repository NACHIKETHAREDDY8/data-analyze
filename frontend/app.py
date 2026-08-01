import os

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
    st.info(
        "This box doesn't answer anything yet — the connection works and the schema "
        "above is real, but there's no AI wired in. That's what we build together in "
        "today's session."
    )
elif not question:
    if schema.get("ok") and schema.get("collections"):
        names = ", ".join(f"`{c['name']}`" for c in schema["collections"])
        st.info(f"The connection above is live and reads {names} in real time. Nothing answers questions yet.")
    else:
        st.info("Connect this to a MongoDB database to see its inferred schema above.")
