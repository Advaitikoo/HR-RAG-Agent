# TalentLens · HR RAG Bot

Multi-resume analysis chatbot for HR teams. Upload candidate PDFs, query in natural language.

## Stack

| Layer      | Tech                                   |
| ---------- | -------------------------------------- |
| Frontend   | Streamlit                              |
| Pipeline   | LangChain                              |
| Vector DB  | FAISS (local)                          |
| Embeddings | HuggingFace `all-MiniLM-L6-v2` (local) |
| LLM        | Groq API (`llama3-70b-8192`)           |

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note:** First run downloads the embedding model (~90 MB). Subsequent runs use the cache.

### 2. Get a Groq API key

Free at [console.groq.com](https://console.groq.com) — generous free tier, very fast inference.

### 3. Run the app

```bash
streamlit run app.py
```

## Usage

1. **Add your Groq API key** in the sidebar
2. **Upload PDF resumes** (multiple at once)
3. **Click ⚡ Index** — resumes are chunked, embedded, stored in FAISS
4. **Ask anything** in the chat:
   - _"Who's the best fit for a Senior Python Developer?"_
   - _"Which candidates have AWS and Kubernetes experience?"_
   - _"Compare the two most experienced backend engineers"_
   - _"Who's best for a junior frontend role?"_

## Architecture

```
PDFs → PyMuPDF (text extract)
     → Groq LLM (metadata extract: name, skills, experience, projects)
     → RecursiveTextSplitter (800 chars, 150 overlap)
     → HuggingFace Embeddings (all-MiniLM-L6-v2, local CPU)
     → FAISS index (saved to /tmp/hr_faiss_index)

Query → MMR Retrieval (k=8, diversity-aware)
      → Group by candidate
      → Groq LLM (ranked analysis with citations)
      → Streamlit chat UI
```

## Files

```
hr-rag-bot/
├── app.py          # Streamlit UI
├── pipeline.py     # RAG pipeline (indexing + querying)
├── requirements.txt
└── README.md
```

## Notes

- All embeddings and vector storage are fully local (no cloud calls)
- Only external call is to Groq API for LLM inference
- FAISS index persists at `/tmp/hr_faiss_index` between sessions
- Re-indexing replaces the previous index
