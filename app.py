import os
import uuid
import streamlit as st
from dotenv import load_dotenv
from pathlib import Path

env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path,override=True)

# Bridge Streamlit Cloud Secrets into os.environ for graph.py
try:
    for key, value in st.secrets.items():
        if isinstance(value, str):
            os.environ[key] = value
except Exception:
    pass


from graph import build_workflow

from langgraph.types import Command
st.set_page_config(page_title="VidScribe AI", page_icon="✍️", layout="wide")
st.title("✍️ VidScribe AI — YouTube-to-Blog Content Engine")
st.caption("Stateful Multi-Agent LangGraph Pipeline with MySQL Persistence & Human-in-the-Loop Review")

@st.cache_resource
def get_app():
    return build_workflow()

graph = get_app()

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

with st.sidebar:
    st.header("Session Controls")
    thread_input = st.text_input("Thread ID (Resume Past Session)", value=st.session_state.thread_id)
    if thread_input != st.session_state.thread_id:
        st.session_state.thread_id = thread_input
    if st.button("New Session"):
        st.session_state.thread_id = str(uuid.uuid4())
        st.rerun()

config = {"configurable": {"thread_id": st.session_state.thread_id}}

youtube_url = st.text_input("Enter YouTube Video URL", placeholder="https://youtube.com...")

if st.button("Generate SEO Blog Post", type="primary") and youtube_url:
    with st.status("Running Multi-Agent Pipeline...", expanded=True) as status:
        for event in graph.stream({"youtube_url": youtube_url}, config=config, stream_mode="updates"):
            for node_name in event:
                st.write(f"✅ Completed step: **{node_name}**")
        status.update(label="Paused for Human Review!", state="complete")

# Inspect current graph state from MySQL
current_state = graph.get_state(config)

if current_state and current_state.values:
    vals = current_state.values

    if vals.get("seo_plan"):
        with st.expander("🎯 Generated SEO Strategy", expanded=True):
            plan = vals["seo_plan"]
            st.markdown(f"**Title:** {plan['catchy_title']}")
            st.markdown(f"**Meta Description:** {plan['meta_description']}")
            st.markdown(f"**Keywords:** `{', '.join(plan['target_keywords'])}`")

    # Check if paused at human_review interrupt
    if current_state.next and "human_review" in current_state.next:
        st.subheader("📝 Draft Ready for Human Review")
        st.markdown(vals.get("draft", ""))
        st.divider()

        col1, col2 = st.columns([1, 2])
        with col1:
            if st.button("✅ Approve & Publish", type="primary"):
                with st.spinner("Finalizing..."):
                    graph.invoke(Command(resume={"approved": True}), config=config)
                st.rerun()
        with col2:
            feedback = st.text_input("Or request revisions:", placeholder="e.g., Add a code snippet section and make intro punchier")
            if st.button("🔄 Request Revision") and feedback:
                with st.spinner("Revising draft with editor loop..."):
                    graph.invoke(Command(resume={"approved": False, "feedback": feedback}), config=config)
                st.rerun()

    elif vals.get("final_blog"):
        st.success("🎉 Approved & Finalized!")
        st.download_button(
            label="⬇️ Download Markdown (.md)",
            data=vals["final_blog"],
            file_name="blog_post.md",
            mime="text/markdown"
        )
        st.markdown(vals["final_blog"])
