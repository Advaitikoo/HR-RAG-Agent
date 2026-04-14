"""
HR RAG Pipeline
────────────────
• Loads PDFs → extracts text with PyMuPDF
• Extracts candidate metadata (name, skills, experience, projects) via Groq
• Chunks with overlap, embeds via HuggingFace (all-MiniLM-L6-v2)
• Stores in FAISS with rich metadata
• Answers HR queries with ranked candidates and justification
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.schema import Document
from groq import Groq


# ── Helpers ───────────────────────────────────────────────────────────────────

def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract full text from a PDF using PyMuPDF."""
    doc = fitz.open(pdf_path)
    pages = []
    for page in doc:
        pages.append(page.get_text("text"))
    doc.close()
    return "\n".join(pages)


def clean_text(text: str) -> str:
    """Remove excessive whitespace."""
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    return text.strip()


def infer_name_from_filename(filename: str) -> str:
    stem = Path(filename).stem
    stem = re.sub(r"[_\-]", " ", stem)
    stem = re.sub(r"(?i)(resume|cv|curriculum|vitae)", "", stem).strip()
    return stem.title() if stem else Path(filename).stem


# ── Pipeline class ────────────────────────────────────────────────────────────

class HRRagPipeline:
    EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
    GROQ_MODEL  = "llama-3.3-70b-versatile"
    INDEX_DIR   = str(Path(__file__).parent / ".hr_faiss_index")

    def __init__(self, groq_api_key: str):
        self.client    = Groq(api_key=groq_api_key)
        self.embeddings = HuggingFaceEmbeddings(
            model_name=self.EMBED_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
        self.vectorstore: FAISS | None = None
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=150,
            separators=["\n\n", "\n", ".", " "],
        )

    # ── Metadata extraction via Groq ──────────────────────────────────────────

    def extract_metadata(self, resume_text: str, filename: str) -> dict:
        """Ask Groq to parse structured candidate metadata from raw resume text."""
        prompt = f"""You are an expert HR analyst. Extract structured information from the resume below.

Return ONLY a JSON object (no markdown fences, no explanation) with these exact keys:
{{
  "name": "Full Name (or inferred from filename if not found)",
  "email": "email or null",
  "phone": "phone or null",
  "location": "city/country or null",
  "current_title": "most recent job title or null",
  "years_experience": "estimated total years as integer or null",
  "skills": ["list", "of", "technical", "skills"],
  "languages": ["programming languages only"],
  "frameworks": ["frameworks and libraries"],
  "tools": ["tools, platforms, cloud services"],
  "education": ["Degree, Institution, Year"],
  "experience": ["Company - Role - Duration - 1-sentence summary"],
  "projects": ["Project name: brief description"],
  "certifications": ["cert name or empty list"],
  "summary": "2-3 sentence professional summary"
}}

Filename hint: {filename}

RESUME:
{resume_text[:6000]}
"""
        try:
            resp = self.client.chat.completions.create(
                model=self.GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=1200,
            )
            raw = resp.choices[0].message.content.strip()
            # Strip markdown fences if present
            raw = re.sub(r"^```[a-z]*\n?", "", raw)
            raw = re.sub(r"\n?```$", "", raw)
            data = json.loads(raw)
            if not data.get("name") or data["name"].lower() in ("full name", "null", ""):
                data["name"] = infer_name_from_filename(filename)
            return data
        except Exception as e:
            return {
                "name": infer_name_from_filename(filename),
                "email": None, "phone": None, "location": None,
                "current_title": None, "years_experience": None,
                "skills": [], "languages": [], "frameworks": [],
                "tools": [], "education": [], "experience": [],
                "projects": [], "certifications": [],
                "summary": resume_text[:300],
            }

    # ── Indexing ──────────────────────────────────────────────────────────────

    def index_resumes(self, pdf_paths: list[str]) -> list[dict]:
        """Process a list of PDF paths, build FAISS index, return candidate summaries."""
        all_docs: list[Document] = []
        candidates: list[dict]   = []

        for path in pdf_paths:
            filename = Path(path).name
            raw_text = extract_text_from_pdf(path)
            text     = clean_text(raw_text)

            if len(text) < 50:
                continue

            meta = self.extract_metadata(text, filename)
            candidate_name = meta["name"]

            # Build a rich metadata string to embed alongside each chunk
            meta_blob = self._build_meta_blob(meta)

            # Prepend metadata to resume text so every chunk carries context
            full_doc = f"[CANDIDATE: {candidate_name}]\n{meta_blob}\n\n---\n\n{text}"

            chunks = self.splitter.split_text(full_doc)

            for i, chunk in enumerate(chunks):
                doc = Document(
                    page_content=chunk,
                    metadata={
                        "candidate_name":  candidate_name,
                        "filename":        filename,
                        "chunk_index":     i,
                        "total_chunks":    len(chunks),
                        "skills":          ", ".join(meta.get("skills", [])),
                        "languages":       ", ".join(meta.get("languages", [])),
                        "frameworks":      ", ".join(meta.get("frameworks", [])),
                        "tools":           ", ".join(meta.get("tools", [])),
                        "current_title":   meta.get("current_title") or "",
                        "years_experience": meta.get("years_experience") or "",
                        "location":        meta.get("location") or "",
                        "summary":         meta.get("summary") or "",
                    },
                )
                all_docs.append(doc)

            candidates.append({
                "name":    candidate_name,
                "file":    filename,
                "meta":    meta,
            })

            # Small delay to respect Groq rate limits
            time.sleep(0.3)

        # Build / replace FAISS index
        self.vectorstore = FAISS.from_documents(all_docs, self.embeddings)
        self.vectorstore.save_local(self.INDEX_DIR)

        return candidates

    def _build_meta_blob(self, meta: dict) -> str:
        parts = []
        if meta.get("current_title"):   parts.append(f"Title: {meta['current_title']}")
        if meta.get("years_experience"):parts.append(f"Experience: {meta['years_experience']} years")
        if meta.get("location"):        parts.append(f"Location: {meta['location']}")
        if meta.get("skills"):          parts.append(f"Skills: {', '.join(meta['skills'])}")
        if meta.get("languages"):       parts.append(f"Languages: {', '.join(meta['languages'])}")
        if meta.get("frameworks"):      parts.append(f"Frameworks: {', '.join(meta['frameworks'])}")
        if meta.get("tools"):           parts.append(f"Tools: {', '.join(meta['tools'])}")
        if meta.get("education"):       parts.append(f"Education: {'; '.join(meta['education'])}")
        if meta.get("certifications"):  parts.append(f"Certifications: {', '.join(meta['certifications'])}")
        if meta.get("summary"):         parts.append(f"Summary: {meta['summary']}")
        return "\n".join(parts)

    # ── Querying ──────────────────────────────────────────────────────────────

    def query(self, question: str, chat_history: list[dict] | None = None, k: int = 8) -> str:
        """Run RAG query and return a formatted markdown answer."""
        if self.vectorstore is None:
            return "⚠️ No resumes indexed yet."

        # Retrieve top-k chunks
        retriever = self.vectorstore.as_retriever(
            search_type="mmr",
            search_kwargs={"k": k, "fetch_k": 20, "lambda_mult": 0.7},
        )
        docs = retriever.invoke(question)

        # Group chunks by candidate
        candidate_chunks: dict[str, list[str]] = {}
        for doc in docs:
            name = doc.metadata.get("candidate_name", "Unknown")
            candidate_chunks.setdefault(name, []).append(doc.page_content)

        # Build context
        context_parts = []
        for name, chunks in candidate_chunks.items():
            combined = "\n\n".join(chunks[:3])  # max 3 chunks per candidate
            context_parts.append(f"### {name}\n{combined}")
        context = "\n\n---\n\n".join(context_parts)

        # Build conversation history for prompt
        history_str = ""
        if chat_history:
            recent = chat_history[-4:]  # last 2 turns
            lines = []
            for m in recent:
                role = "HR" if m["role"] == "user" else "Assistant"
                lines.append(f"{role}: {m['content'][:300]}")
            history_str = "\n".join(lines)

        system_prompt = """You are TalentLens, an expert HR AI assistant.
Your job: analyze candidate resumes and answer HR queries with precision.

Guidelines:
- Rank candidates by relevance to the role/query
- Cite specific skills, experience, projects from their resume
- Use clear structure: lead with best candidate, then runners-up
- Be concise but specific — HR needs actionable insights
- Use markdown: **bold names**, bullet lists, clear headers
- If comparing, use a brief comparison table
- Always end with a 1-line hiring recommendation
"""

        user_prompt = f"""CONVERSATION HISTORY:
{history_str or 'None'}

RETRIEVED CANDIDATE PROFILES:
{context}

HR QUERY: {question}

Provide a structured, ranked analysis. Cite candidate names and specific evidence from their profiles.
"""

        resp = self.client.chat.completions.create(
            model=self.GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=1500,
        )
        return resp.choices[0].message.content.strip()