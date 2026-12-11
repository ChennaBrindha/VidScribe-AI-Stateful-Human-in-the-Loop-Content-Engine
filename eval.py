import os
import time
       
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from graph import build_workflow

load_dotenv()

class JudgeScore(BaseModel):
    seo_alignment: int = Field(description="1-10 score for keyword & title alignment")
    readability_structure: int = Field(description="1-10 score for formatting and clarity")
    factual_depth: int = Field(description="1-10 score for preserving source insights")
    reasoning: str = Field(description="Brief justification for scores")

def evaluate_thread(thread_id: str):
    graph = build_workflow()
    config = {"configurable": {"thread_id": thread_id}}
    history = list(graph.get_state_history(config))

    drafts = [snap.values["draft"] for snap in reversed(history) if snap.values.get("draft")]
    # Deduplicate consecutive identical drafts
    unique_drafts = []
    for d in drafts:
        if not unique_drafts or d != unique_drafts[-1]:
            unique_drafts.append(d)

    if not unique_drafts:
        print(f"No drafts found for thread {thread_id}")
        return

    judge_llm = ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0.0,
        api_key=os.getenv("GROQ_API_KEY")
    ).with_structured_output(JudgeScore)

    prompt = ChatPromptTemplate.from_template(
        "Score this blog post objectively on SEO alignment, readability, and factual depth:\n\n{draft}"
    )

    print(f"\n=== Evaluation Report for Thread: {thread_id} ===")
    for idx, draft_text in enumerate(unique_drafts, 1):
        if idx > 1:
            time.sleep(10)  # Avoid Groq 8,000 TPM rate limit between drafts
        res: JudgeScore = (prompt | judge_llm).invoke({"draft": draft_text})
        avg = round((res.seo_alignment + res.readability_structure + res.factual_depth) / 3, 2)
        print(f"\nVersion {idx} | Overall: {avg}/10 (SEO: {res.seo_alignment}, Structure: {res.readability_structure}, Depth: {res.factual_depth})")
        print(f"Notes: {res.reasoning}")

if __name__ == "__main__":
    sample_thread = input("Enter a completed Thread ID from Streamlit to benchmark: ").strip()
    evaluate_thread(sample_thread)
