import os
import uuid
import streamlit as st
from dotenv import load_dotenv
from langgraph.types import Command
from graph import build_workflow

load_dotenv(override=True)

try:
    for key, value in st.secrets.items():
        os.environ[key] = str(value)
except Exception:
    pass


st.set_page_config(
    page_title="VidScribe AI | Content Engine",
    #page_icon="",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Custom Aesthetic SaaS Styling ---
st.markdown("""
<style>
    /* Clean page spacing & modern typography */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1150px;
    }
    /* Gradient Hero Title */
    .hero-title {
        font-size: 2.6rem;
        font-weight: 800;
        background: linear-gradient(90deg, #FF6B6B 0%, #A78BFA 50%, #38BDF8 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
        letter-spacing: -0.5px;
    }
    .hero-subtitle {
        color: #94A3B8;
        font-size: 1.05rem;
        margin-bottom: 1.8rem;
    }
    /* Glassmorphic Card */
    .glass-card {
        background: rgba(30, 41, 59, 0.55);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 14px;
        padding: 1.4rem 1.6rem;
        margin-bottom: 1.2rem;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
    }
    /* Keyword Badges */
    .kw-pill {
        display: inline-block;
        background: rgba(167, 139, 250, 0.15);
        color: #C4B5FD;
        border: 1px solid rgba(167, 139, 250, 0.35);
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 500;
        margin: 4px 6px 4px 0;
    }
    /* Status Pill */
    .status-badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-bottom: 0.8rem;
    }
    .badge-review {
        background: rgba(251, 191, 36, 0.15);
        color: #FCD34D;
        border: 1px solid rgba(251, 191, 36, 0.35);
    }
    .badge-done {
        background: rgba(52, 211, 153, 0.15);
        color: #6EE7B7;
        border: 1px solid rgba(52, 211, 153, 0.35);
    }
    /* Polished Primary Buttons */
    div.stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #EC4899 0%, #8B5CF6 100%);
        border: none;
        border-radius: 10px;
        padding: 0.55rem 1.4rem;
        font-weight: 600;
        color: white;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    div.stButton > button[kind="primary"]:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 20px rgba(139, 92, 246, 0.4);
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def get_app():
    return build_workflow()

graph = get_app()

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

# --- Sidebar: Clean Session & Architecture Info ---
with st.sidebar:
    st.markdown("### ⚡ Workspace")
    thread_input = st.text_input("Active Thread ID", value=st.session_state.thread_id)
    if thread_input != st.session_state.thread_id:
        st.session_state.thread_id = thread_input

    if st.button("＋ New Session", use_container_width=True):
        st.session_state.thread_id = str(uuid.uuid4())
        st.rerun()

    st.divider()
    st.markdown("### 🧠 Agent Pipeline")
    st.caption(
        "1. **Ingestion:** Auto-transcript + cloud fallback\n"
        "2. **Router:** Direct vs. Map-Reduce (>6k tokens)\n"
        "3. **SEO Strategist:** Structured Pydantic plan\n"
        "4. **Writer-Editor Loop:** Self-critique up to 3x\n"
        "5. **HITL Gate:** MySQL-persisted human review"
    )

config = {"configurable": {"thread_id": st.session_state.thread_id}}

# --- Hero Header ---
st.markdown('<div class="hero-title">✨ VidScribe AI</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="hero-subtitle">Transform YouTube videos into publication-ready, SEO-optimized articles with stateful multi-agent orchestration.</div>',
    unsafe_allow_html=True
)

# --- Input Section ---
with st.container(border=True):
    col_url, col_btn = st.columns([4, 1], vertical_alignment="bottom")
    with col_url:
        youtube_url = st.text_input(
            "YouTube Video URL",
            placeholder="https://youtube.com...",
        )
    with col_btn:
        generate_clicked = st.button("✨ Generate", type="primary", use_container_width=True)

    with st.expander("📝 Optional: Paste Transcript or Notes manually"):
        manual_transcript = st.text_area(
            "Custom Source Text",
            height=110,
            label_visibility="collapsed",
            placeholder="Paste transcript or notes here to bypass YouTube fetching..."
        )

if generate_clicked and (youtube_url or manual_transcript):
    with st.status("🚀 Orchestrating multi-agent workflow...", expanded=True) as status:
        initial_input = {
            "youtube_url": youtube_url or "https://youtu.be",
            "transcript": manual_transcript
        }
        for event in graph.stream(initial_input, config=config, stream_mode="updates"):
            for node_name in event:
                st.write(f"✔️ Completed **{node_name.replace('_', ' ').title()}**")
        status.update(label="⏸️ Ready for your review!", state="complete")

# --- State & Output Display ---
current_state = graph.get_state(config)

if current_state and current_state.values:
    vals = current_state.values

    # 1. SEO Strategy Card
    if vals.get("seo_plan"):
        plan = vals["seo_plan"]
        kw_html = "".join([f'<span class="kw-pill">#{kw}</span>' for kw in plan["target_keywords"]])
        st.markdown(f"""
        <div class="glass-card">
            <div style="font-size:0.8rem; text-transform:uppercase; letter-spacing:1px; color:#94A3B8; margin-bottom:6px;">
                🎯 Generated SEO Blueprint
            </div>
            <div style="font-size:1.35rem; font-weight:700; color:#F8FAFC; margin-bottom:8px;">
                {plan['catchy_title']}
            </div>
            <div style="color:#CBD5E1; font-size:0.95rem; margin-bottom:12px;">
                {plan['meta_description']}
            </div>
            <div>{kw_html}</div>
        </div>
        """, unsafe_allow_html=True)

    # 2. Human-in-the-Loop Review State
    if current_state.next and "human_review" in current_state.next:
        st.markdown('<span class="status-badge badge-review">⏳ Awaiting Human Approval</span>', unsafe_allow_html=True)

        tab_preview, tab_raw = st.tabs(["📖 Article Preview", "🧾 Raw Markdown"])
        with tab_preview:
            with st.container(border=True):
                st.markdown(vals.get("draft", ""))
        with tab_raw:
            st.code(vals.get("draft", ""), language="markdown")

        st.markdown("### 🎛️ Editorial Decision")
        col_approve, col_revise = st.columns([1, 3], vertical_alignment="bottom")
        with col_approve:
            if st.button("✅ Approve & Publish", type="primary", use_container_width=True):
                with st.spinner("Finalizing article in MySQL..."):
                    graph.invoke(Command(resume={"approved": True}), config=config)
                st.rerun()
        with col_revise:
            c_input, c_btn = st.columns([3, 1], vertical_alignment="bottom")
            with c_input:
                feedback = st.text_input(
                    "Revision Notes",
                    label_visibility="collapsed",
                    placeholder="Ask the agents to tweak tone, add examples, or shorten sections..."
                )
            with c_btn:
                if st.button("🔄 Revise", use_container_width=True) and feedback:
                    with st.spinner("Running writer-editor revision loop..."):
                        graph.invoke(Command(resume={"approved": False, "feedback": feedback}), config=config)
                    st.rerun()

    # 3. Approved & Finalized State
    elif vals.get("final_blog"):
        st.markdown('<span class="status-badge badge-done">✅ Published & Persisted</span>', unsafe_allow_html=True)

        col_dl, _ = st.columns([1, 3])
        with col_dl:
            st.download_button(
                label="⬇️ Download Markdown (.md)",
                data=vals["final_blog"],
                file_name="vidscribe_article.md",
                mime="text/markdown",
                type="primary",
                use_container_width=True
            )

        tab_final, tab_md = st.tabs(["📖 Published Article", "🧾 Markdown Source"])
        with tab_final:
            with st.container(border=True):
                st.markdown(vals["final_blog"])
        with tab_md:
            st.code(vals["final_blog"], language="markdown")
