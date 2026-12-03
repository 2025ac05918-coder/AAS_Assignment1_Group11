import streamlit as st
from pipeline import run, load, select, event
st.set_page_config(page_title="Group 11 L&D",layout="wide")
st.title("Enterprise L&D competency pipeline")
st.caption("Synthetic data only • recommendations require human review")
results,q,logs=run()
st.metric("Valid cases",len(results))
st.subheader("Quality gate: quarantined records")
st.json(q)
case=st.selectbox("Employee journey",results,format_func=lambda r:r["id"]+" — "+r["track"])
st.subheader("Unified features")
st.json(case["features"])
st.subheader("Original training plan and rubrics")
st.dataframe(case["before"]["timeline"],use_container_width=True)
hours=st.slider("Learning hours in first two weeks",0.0,6.0,1.5,0.5)
if st.button("Apply schedule event"):
    revised=event(select(case["features"],load("catalog.json")),case["features"]["capacity"],case["before"]["timeline"],hours)
    st.session_state["revision"]=(case["id"],revised)
if st.session_state.get("revision",(None,))[0]==case["id"]:
    revised=st.session_state["revision"][1]
    st.subheader("Revised draft timeline")
    st.dataframe(revised["timeline"],use_container_width=True)
    st.subheader("Versioned diff")
    st.dataframe(revised["diff"],use_container_width=True)
st.subheader("Execution audit")
st.dataframe(logs,use_container_width=True)
