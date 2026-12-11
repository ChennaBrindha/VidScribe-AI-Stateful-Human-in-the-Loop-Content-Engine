# VidScribe-AI-Stateful-Human-in-the-Loop-Content-Engine
# ✍️ VidScribe AI — Stateful Human-in-the-Loop Content Engine

VidScribe AI is a fault-tolerant, multi-agent LangGraph application that transforms long-form YouTube videos into SEO-optimized, publication-ready blog posts with MySQL state persistence and asynchronous Human-in-the-Loop (HITL) review.

## Architecture
1. **Transcript Extraction & Token Routing:** Fetches YouTube captions and routes short transcripts directly or long videos (>6,000 tokens) through a Map-Reduce summarization pipeline.
2. **Structured SEO Planning:** Generates a validated Pydantic `SEOPlan` (title, meta description, target keywords, H2 outline).
3. **Writer-Editor Reflection Loop:** Iteratively drafts and critiques the post (up to 3 cycles) until quality and keyword density pass an 8/10 threshold.
4. **Human-in-the-Loop Checkpointing:** Pauses execution via LangGraph `interrupt()` and persists state to MySQL (`PyMySQLSaver`), allowing users to approve or request revisions across sessions.

## Quickstart
1. Clone the repository and copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the Streamlit app:
   ```bash
   streamlit run app.py
   ```
4. Run automated quality benchmarks on any session `thread_id`:
   ```bash
   python eval.py
   ```
