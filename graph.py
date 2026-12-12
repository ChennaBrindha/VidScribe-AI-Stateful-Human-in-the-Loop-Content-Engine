

"""(model='openai/gpt-oss-120b',model_provider='Groq',temperature=0"""

import os

import re
import urllib.request
from urllib.parse import urlparse, unquote
import json
from dotenv import load_dotenv
load_dotenv(override=True)
from typing import TypedDict, List, Optional, Literal
from pydantic import BaseModel, Field
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import RequestBlocked, IpBlocked, TranscriptsDisabled, NoTranscriptFound
from langchain_groq import ChatGroq

from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langgraph.checkpoint.mysql.pymysql import PyMySQLSaver
import pymysql

# --- 1. Pydantic Schemas for Structured Outputs ---
class SEOPlan(BaseModel):
    catchy_title: str = Field(description="High-CTR, SEO-optimized blog post title")
    meta_description: str = Field(description="150-character SEO meta summary")
    target_keywords: List[str] = Field(description="5-7 primary and secondary SEO keywords")
    outline: List[str] = Field(description="Logical H2 section headings for the blog post")

class EditorCritique(BaseModel):
    score: float = Field(description="Quality & SEO score from 1 to 10")
    passed: bool = Field(description="True if score >= 8 and ready for human review")
    feedback: str = Field(description="Actionable improvements if score < 8")

# --- 2. Graph State ---
class BlogState(TypedDict):
    youtube_url: str
    transcript: str
    token_estimate: int
    condensed_context: str
    seo_plan: Optional[dict]
    draft: str
    critique_feedback: str
    revision_count: int
    human_approved: bool
    human_feedback: str
    final_blog: str

# --- 3. LLM Initialization ---
def get_llm():
    # Using active Groq production model
    return ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0,
        api_key=os.getenv("GROQ_API_KEY")
    )

# --- 4. Graph Nodes ---
def fetch_youtube_metadata(video_id: str) -> str:
    """3-step cloud fallback: Supadata -> YouTube oEmbed -> Noembed public proxy."""
    # 1. Optional Supadata API (fetches full spoken transcript even on cloud servers)
    supadata_key = os.getenv("SUPADATA_API_KEY")
    if supadata_key:
        try:
            api_url = f"https://supadata.ai{video_id}&text=true"
            req = urllib.request.Request(api_url, headers={"x-api-key": supadata_key})
            res = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
            if res.get("content"):
                return res["content"]
        except Exception:
            pass

    # 2. Try YouTube oEmbed and Noembed (works even on cloud IPs and music/movie clips)
    endpoints = [
        f"https://youtube.com{video_id}&format=json",
        f"https://noembed.com{video_id}"
    ]
    for endpoint in endpoints:
        try:
            req = urllib.request.Request(endpoint, headers={"User-Agent": "Mozilla/5.0"})
            data = json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8"))
            title = data.get("title", "")
            author = data.get("author_name", "")
            if title:
                return f"Video Title: {title}\nChannel: {author}"
        except Exception:
            continue

    return ""





def fetch_transcript(state: BlogState) -> dict:
    # 1. If user pasted transcript/notes directly, use that immediately
    if state.get("transcript") and state["transcript"].strip():
        text = state["transcript"].strip()
        return {
            "transcript": text,
            "token_estimate": len(text) // 4,
            "revision_count": 0,
            "critique_feedback": "",
            "human_feedback": ""
        }

    url = state["youtube_url"]
    match = re.search(r"(?:v=|\/)([0-9A-Za-z_-]{11}).*", url)
    if not match:
        raise ValueError("Invalid YouTube URL provided.")
    video_id = match.group(1)

    # 2. Try direct caption fetch (works on local PCs), fallback to metadata on cloud IPs
    try:
        ytt_api = YouTubeTranscriptApi()
        transcript_list = ytt_api.fetch(video_id).to_raw_data()
        full_text = " ".join(item["text"] for item in transcript_list)
    except Exception:
        full_text = fetch_youtube_metadata(video_id)
        if not full_text or not full_text.strip():
            raise ValueError(
            "YouTube blocked transcript access from this cloud server IP (or the video has no captions). "
            "Please paste the video's transcript or topic notes in the 'Optional: Paste Transcript or Notes manually' box above!"
        )

    return {
        "transcript": full_text,
        "token_estimate": len(full_text) // 4,
        "revision_count": 0,
        "critique_feedback": "",
        "human_feedback": ""
    }



def route_by_length(state: BlogState) -> Literal["direct_pass", "map_reduce"]:
    return "map_reduce" if state["token_estimate"] > 6000 else "direct_pass"

def direct_pass(state: BlogState) -> dict:
    return {"condensed_context": state["transcript"]}

def map_reduce_summary(state: BlogState) -> dict:
    llm = get_llm()
    text = state["transcript"]
    chunk_size = 12000
    chunks = [text[i:i + chunk_size] for i in range(0, len(text), chunk_size)]

    map_prompt = ChatPromptTemplate.from_template(
        "Extract the key takeaways, facts, code examples, and core arguments from this transcript segment:\n\n{chunk}"
    )
    map_chain = map_prompt | llm
    summaries = [map_chain.invoke({"chunk": c}).content for c in chunks]

    reduce_prompt = ChatPromptTemplate.from_template(
        "Combine these segment notes into a comprehensive, well-structured master brief preserving all technical depth:\n\n{notes}"
    )
    combined = (reduce_prompt | llm).invoke({"notes": "\n\n---\n\n".join(summaries)}).content
    return {"condensed_context": combined}

def generate_seo_plan(state: BlogState) -> dict:
    llm = get_llm().with_structured_output(SEOPlan)
    prompt = ChatPromptTemplate.from_template(
        """You are an SEO strategist. Always return a valid SEOPlan object—never ask follow-up questions.Analyze this video brief and generate a complete SEO blog strategy:{context}"""
    )
    plan: SEOPlan = (prompt | llm).invoke({"context": state["condensed_context"]})
    return {"seo_plan": plan.model_dump()}

def write_draft(state: BlogState) -> dict:
    llm = get_llm()
    plan = state["seo_plan"]
    feedback_section = ""
    if state.get("critique_feedback"):
        feedback_section += f"\nEditor Critique to Address:\n{state['critique_feedback']}\n"
    if state.get("human_feedback"):
        feedback_section += f"\nHuman Reviewer Notes to Incorporate:\n{state['human_feedback']}\n"

    prompt = ChatPromptTemplate.from_template(
        """Write an engaging, deeply informative, publication-ready Markdown blog post.
Title: {title}
Target Keywords: {keywords}
Outline: {outline}
{feedback}

Source Material:
{context}

STRICT GROUNDING RULE: Rely ONLY on facts, figures, and claims present in the Source Material above. Do NOT invent or speculate on view counts, release dates, streaming stats, or external citations. If the source material is brief, focus on conceptual analysis, thematic breakdown, and actionable takeaways rather than fabricated statistics.

Use clear headings, bullet points, bold emphasis, and a strong conclusion."""
    )
    response = (prompt | llm).invoke({
        "title": plan["catchy_title"],
        "keywords": ", ".join(plan["target_keywords"]),
        "outline": "\n".join(plan["outline"]),
        "feedback": feedback_section,
        "context": state["condensed_context"]
    })
    return {
        "draft": response.content,
        "revision_count": state.get("revision_count", 0) + 1
    }


def editor_review(state: BlogState) -> dict:
    llm = get_llm().with_structured_output(EditorCritique)
    prompt = ChatPromptTemplate.from_template(
        """Evaluate this blog draft against the SEO plan and source depth.
Target Keywords: {keywords}
Draft:
{draft}

Score from 1-10. Set passed=True only if score >= 8 and all keywords are naturally integrated."""
    )
    critique: EditorCritique = (prompt | llm).invoke({
        "keywords": ", ".join(state["seo_plan"]["target_keywords"]),
        "draft": state["draft"]
    })
    return {
        "critique_feedback": "" if critique.passed else critique.feedback
    }

def route_after_editor(state: BlogState) -> Literal["write_draft", "human_review"]:
    if state["critique_feedback"] and state["revision_count"] < 3:
        return "write_draft"
    return "human_review"

def human_review(state: BlogState) -> dict:
    # Pauses execution and persists state to MySQL until user resumes via Command
    decision = interrupt({
        "message": "Review the generated SEO blog post. Approve or provide revision notes.",
        "seo_plan": state["seo_plan"],
        "draft": state["draft"]
    })

    if decision.get("approved", False):
        return {
            "human_approved": True,
            "final_blog": state["draft"],
            "human_feedback": ""
        }
    return {
        "human_approved": False,
        "human_feedback": decision.get("feedback", "Please refine tone and clarity.")
    }

def route_after_human(state: BlogState) -> Literal["write_draft", "__end__"]:
    return "__end__" if state.get("human_approved") else "write_draft"

# --- 5. Compile Graph with MySQL Checkpointer ---
def get_mysql_connection():
    uri = os.getenv("MYSQL_URI")
    if not uri:
        raise ValueError("MYSQL_URI environment variable is missing.")

    parsed = urlparse(uri)
    return pymysql.connect(
        host=parsed.hostname,
        port=parsed.port or 4000,
        user=unquote(parsed.username),
        password=unquote(parsed.password),
        database=parsed.path.lstrip("/") or "test",
        ssl={"ssl": True},
        autocommit=True
    )

def build_workflow():
    conn = get_mysql_connection()
    checkpointer = PyMySQLSaver(conn)
    checkpointer.setup()

    builder = StateGraph(BlogState)
    builder.add_node("fetch_transcript", fetch_transcript)
    builder.add_node("direct_pass", direct_pass)
    builder.add_node("map_reduce", map_reduce_summary)
    builder.add_node("generate_seo_plan", generate_seo_plan)
    builder.add_node("write_draft", write_draft)
    builder.add_node("editor_review", editor_review)
    builder.add_node("human_review", human_review)

    builder.add_edge(START, "fetch_transcript")
    builder.add_conditional_edges("fetch_transcript", route_by_length)
    builder.add_edge("direct_pass", "generate_seo_plan")
    builder.add_edge("map_reduce", "generate_seo_plan")
    builder.add_edge("generate_seo_plan", "write_draft")
    builder.add_edge("write_draft", "editor_review")
    builder.add_conditional_edges("editor_review", route_after_editor)
    builder.add_conditional_edges("human_review", route_after_human)

    return builder.compile(checkpointer=checkpointer)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(override=True)
    
    workflow = build_workflow()
    print("✅ Graph compiled and connected to MySQL successfully!")
