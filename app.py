import streamlit as st
import os
import time
from pathlib import Path
from pipeline import HRRagPipeline

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="TalentLens · HR Intelligence",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Mono:wght@300;400;500&family=Instrument+Sans:wght@400;500;600&display=swap');

:root {
    --ink:       #edeae3;
    --paper:     #111210;
    --cream:     #191a18;
    --accent:    #e8845a;
    --accent2:   #5a9be8;
    --muted:     #6b6d66;
    --border:    #2a2c28;
    --success:   #4eba82;
    --tag-bg:    #1e201c;
}

html, body, [data-testid="stAppViewContainer"] {
    background: var(--paper);
    font-family: 'Instrument Sans', sans-serif;
    color: var(--ink);
}

[data-testid="stSidebar"] {
    background: var(--cream);
    border-right: 1.5px solid var(--border);
}

[data-testid="stSidebar"] > div { padding: 1.5rem 1.2rem; }

h1, h2, h3 {
    font-family: 'DM Serif Display', serif;
    letter-spacing: -0.02em;
}

/* ── Sidebar brand ── */
.brand-title {
    font-family: 'DM Serif Display', serif;
    font-size: 1.7rem;
    color: var(--ink);
    line-height: 1.1;
    margin-bottom: 0.15rem;
}
.brand-sub {
    font-family: 'DM Mono', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.18em;
    color: var(--muted);
    text-transform: uppercase;
    margin-bottom: 1.5rem;
}
.brand-rule { border: none; border-top: 1.5px solid var(--border); margin: 1rem 0; }

/* ── Upload zone ── */
[data-testid="stFileUploader"] {
    background: var(--tag-bg);
    border: 2px dashed var(--border);
    border-radius: 10px;
    transition: border-color 0.2s;
}
[data-testid="stFileUploader"]:hover { border-color: var(--accent); }

/* ── Candidate cards ── */
.candidate-card {
    background: var(--tag-bg);
    border: 1.5px solid var(--border);
    border-radius: 10px;
    padding: 0.75rem 1rem;
    margin-bottom: 0.5rem;
    display: flex;
    align-items: center;
    gap: 0.75rem;
    font-size: 0.85rem;
}
.candidate-dot {
    width: 8px; height: 8px;
    border-radius: 50%;
    background: var(--success);
    flex-shrink: 0;
}
.candidate-name { font-weight: 600; font-size: 0.88rem; }
.candidate-file { color: var(--muted); font-size: 0.75rem; font-family: 'DM Mono', monospace; }

/* ── Chat messages ── */
.chat-wrap {
    max-height: 540px;
    overflow-y: auto;
    padding: 1rem 0.5rem;
    display: flex;
    flex-direction: column;
    gap: 1.2rem;
}

.msg-user {
    align-self: flex-end;
    background: #2a2c28;
    color: var(--ink);
    border-radius: 16px 16px 4px 16px;
    padding: 0.75rem 1.1rem;
    max-width: 72%;
    font-size: 0.88rem;
    line-height: 1.55;
}

.msg-assistant {
    align-self: flex-start;
    background: var(--tag-bg);
    border: 1.5px solid var(--border);
    border-radius: 4px 16px 16px 16px;
    padding: 0.9rem 1.2rem;
    max-width: 85%;
    font-size: 0.88rem;
    line-height: 1.65;
}

.msg-assistant h4 {
    font-family: 'DM Serif Display', serif;
    font-size: 1rem;
    margin: 0.8rem 0 0.3rem;
    color: var(--accent);
}

.msg-meta {
    font-family: 'DM Mono', monospace;
    font-size: 0.65rem;
    color: var(--muted);
    margin-top: 0.4rem;
}

/* ── Score badge ── */
.score-badge {
    display: inline-block;
    background: var(--tag-bg);
    border-radius: 4px;
    padding: 0.1rem 0.45rem;
    font-family: 'DM Mono', monospace;
    font-size: 0.72rem;
    color: var(--accent);
    font-weight: 500;
    margin-left: 0.3rem;
}

/* ── Thinking indicator ── */
.thinking {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    color: var(--muted);
    font-size: 0.82rem;
    font-family: 'DM Mono', monospace;
    padding: 0.5rem 0;
}
.dot-pulse span {
    display: inline-block;
    width: 5px; height: 5px;
    border-radius: 50%;
    background: var(--muted);
    animation: pulse 1.2s infinite;
    margin: 0 1.5px;
}
.dot-pulse span:nth-child(2) { animation-delay: 0.2s; }
.dot-pulse span:nth-child(3) { animation-delay: 0.4s; }
@keyframes pulse { 0%,80%,100%{opacity:.2;transform:scale(0.8)} 40%{opacity:1;transform:scale(1)} }

/* ── Stats strip ── */
.stats-strip {
    display: flex;
    gap: 1.5rem;
    background: var(--cream);
    border-radius: 8px;
    padding: 0.7rem 1.1rem;
    margin-bottom: 1.2rem;
    border: 1px solid var(--border);
}
.stat-item { text-align: center; }
.stat-val {
    font-family: 'DM Serif Display', serif;
    font-size: 1.4rem;
    color: var(--accent);
    line-height: 1;
}
.stat-lbl {
    font-family: 'DM Mono', monospace;
    font-size: 0.62rem;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.1em;
}

/* ── Welcome card ── */
.welcome-card {
    background: var(--tag-bg);
    border: 1.5px solid var(--border);
    border-radius: 12px;
    padding: 2rem 2.5rem;
    text-align: center;
    margin: 2rem 0;
}
.welcome-card h2 {
    font-family: 'DM Serif Display', serif;
    font-size: 1.8rem;
    margin-bottom: 0.5rem;
}
.welcome-card p { color: var(--muted); font-size: 0.9rem; line-height: 1.7; }

/* ── Query chips ── */
.chip-row { display: flex; flex-wrap: wrap; gap: 0.5rem; margin: 0.5rem 0 1rem; }
.chip {
    background: var(--tag-bg);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 0.35rem 0.9rem;
    font-size: 0.78rem;
    color: var(--ink);
    cursor: pointer;
    transition: all 0.15s;
    font-family: 'Instrument Sans', sans-serif;
}
.chip:hover { background: var(--accent); color: white; border-color: var(--accent); }

/* ── Buttons ── */
.stButton > button {
    background: #2a2c28 !important;
    color: var(--ink) !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    font-family: 'Instrument Sans', sans-serif !important;
    font-weight: 600 !important;
    letter-spacing: 0.02em !important;
    padding: 0.55rem 1.4rem !important;
    transition: opacity 0.2s !important;
}
.stButton > button:hover { opacity: 0.82 !important; }

.stButton.danger > button {
    background: var(--accent) !important;
}

/* ── Input ── */
.stTextInput input, .stChatInput textarea {
    border: 1.5px solid var(--border) !important;
    border-radius: 8px !important;
    font-family: 'Instrument Sans', sans-serif !important;
    font-size: 0.88rem !important;
    background: var(--tag-bg) !important;
    color: var(--ink) !important;
}
.stTextInput input:focus, .stChatInput textarea:focus {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 3px rgba(232,132,90,0.15) !important;
}

/* ── Misc ── */
.section-label {
    font-family: 'DM Mono', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 0.6rem;
    margin-top: 1.2rem;
}

hr.divider { border: none; border-top: 1px solid var(--border); margin: 1.2rem 0; }

[data-testid="stChatMessage"] { background: transparent !important; }
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
if "pipeline"       not in st.session_state: st.session_state.pipeline       = None
if "chat_history"   not in st.session_state: st.session_state.chat_history   = []
if "candidates"     not in st.session_state: st.session_state.candidates     = []
if "groq_key"       not in st.session_state: st.session_state.groq_key       = ""
if "indexed"        not in st.session_state: st.session_state.indexed        = False
if "pending_query"  not in st.session_state: st.session_state.pending_query  = ""

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="brand-title">Talent<br><i>Lens</i></div>', unsafe_allow_html=True)
    st.markdown('<div class="brand-sub">HR Intelligence Platform</div>', unsafe_allow_html=True)
    st.markdown('<hr class="brand-rule">', unsafe_allow_html=True)

    # API Key
    st.markdown('<div class="section-label">⚙ Configuration</div>', unsafe_allow_html=True)
    groq_key = st.text_input(
        "Groq API Key",
        value=st.session_state.groq_key,
        type="password",
        placeholder="gsk_...",
        help="Get your free key at console.groq.com"
    )
    if groq_key: st.session_state.groq_key = groq_key

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown('<div class="section-label">📄 Resume Upload</div>', unsafe_allow_html=True)

    uploaded_files = st.file_uploader(
        "Drop PDF resumes here",
        type=["pdf"],
        accept_multiple_files=True,
        label_visibility="collapsed",
    )

    if uploaded_files:
        st.markdown(f'<div class="section-label">✓ {len(uploaded_files)} file(s) ready</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        index_btn = st.button("⚡ Index", use_container_width=True, disabled=not uploaded_files or not st.session_state.groq_key)
    with col2:
        clear_btn = st.button("🗑 Clear", use_container_width=True)

    if clear_btn:
        st.session_state.pipeline     = None
        st.session_state.chat_history = []
        st.session_state.candidates   = []
        st.session_state.indexed      = False
        st.rerun()

    if index_btn and uploaded_files and st.session_state.groq_key:
        save_dir = Path(__file__).parent / ".hr_resumes"
        save_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for f in uploaded_files:
            p = save_dir / f.name
            p.write_bytes(f.read())
            paths.append(str(p))

        with st.spinner("Building vector index…"):
            try:
                pipeline = HRRagPipeline(groq_api_key=st.session_state.groq_key)
                candidates = pipeline.index_resumes(paths)
                st.session_state.pipeline   = pipeline
                st.session_state.candidates = candidates
                st.session_state.indexed    = True
                st.session_state.chat_history = []
                st.success(f"Indexed {len(candidates)} candidate(s)!")
            except Exception as e:
                st.error(f"Indexing failed: {e}")

    # Candidate list
    if st.session_state.candidates:
        st.markdown('<hr class="divider">', unsafe_allow_html=True)
        st.markdown('<div class="section-label">👥 Indexed Candidates</div>', unsafe_allow_html=True)
        for c in st.session_state.candidates:
            st.markdown(f"""
            <div class="candidate-card">
                <div class="candidate-dot"></div>
                <div>
                    <div class="candidate-name">{c['name']}</div>
                    <div class="candidate-file">{c['file']}</div>
                </div>
            </div>""", unsafe_allow_html=True)

        # Stats
        st.markdown('<hr class="divider">', unsafe_allow_html=True)
        st.markdown(f"""
        <div class="stats-strip">
            <div class="stat-item">
                <div class="stat-val">{len(st.session_state.candidates)}</div>
                <div class="stat-lbl">Candidates</div>
            </div>
            <div class="stat-item">
                <div class="stat-val">{len(st.session_state.chat_history)}</div>
                <div class="stat-lbl">Queries</div>
            </div>
        </div>""", unsafe_allow_html=True)

# ── Main area ──────────────────────────────────────────────────────────────────
st.markdown('<h1 style="font-family:\'DM Serif Display\',serif;font-size:2.2rem;margin-bottom:0.1rem;">Candidate Intelligence</h1>', unsafe_allow_html=True)
st.markdown('<p style="color:var(--muted);font-size:0.88rem;margin-bottom:1.5rem;">Ask natural-language questions across all indexed resumes.</p>', unsafe_allow_html=True)

if not st.session_state.indexed:
    st.markdown("""
    <div class="welcome-card">
        <h2>Ready when you are</h2>
        <p>Upload candidate PDFs in the sidebar, add your Groq API key,<br>
        then click <strong>⚡ Index</strong> to build the talent database.<br><br>
        Once indexed, ask anything — role fits, skill gaps, experience comparisons.</p>
    </div>
    """, unsafe_allow_html=True)
else:
    # Suggested queries
    suggested = [
        "Who's best for a Senior Python Developer role?",
        "Which candidates have machine learning experience?",
        "Compare backend vs frontend skills",
        "Who has the most leadership experience?",
        "Best fit for a DevOps/Cloud role?",
        "Who recently graduated or is entry-level?",
    ]
    st.markdown('<div class="section-label">💡 Suggested queries — click to ask</div>', unsafe_allow_html=True)
    cols = st.columns(3)
    for i, s in enumerate(suggested):
        with cols[i % 3]:
            if st.button(s, key=f"chip_{i}", use_container_width=True):
                st.session_state.pending_query = s
                st.rerun()

    st.markdown('<hr class="divider">', unsafe_allow_html=True)

    # Chat history
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_history:
            if msg["role"] == "user":
                with st.chat_message("user", avatar="🧑‍💼"):
                    st.markdown(msg["content"])
            else:
                with st.chat_message("assistant", avatar="🔍"):
                    st.markdown(msg["content"], unsafe_allow_html=True)

    # Chat input
    user_input = st.chat_input("Ask about candidates… e.g. 'Who has React and 3+ years experience?'")

    # Handle pending query from chip clicks
    if st.session_state.pending_query:
        user_input = st.session_state.pending_query
        st.session_state.pending_query = ""

    if user_input:
        st.session_state.chat_history.append({"role": "user", "content": user_input})

        with st.chat_message("user", avatar="🧑‍💼"):
            st.markdown(user_input)

        with st.chat_message("assistant", avatar="🔍"):
            with st.spinner("Scanning resumes…"):
                try:
                    response = st.session_state.pipeline.query(
                        user_input,
                        chat_history=st.session_state.chat_history[:-1]
                    )
                    st.markdown(response, unsafe_allow_html=True)
                    st.session_state.chat_history.append({"role": "assistant", "content": response})
                except Exception as e:
                    err = f"⚠️ Query failed: {e}"
                    st.error(err)
                    st.session_state.chat_history.append({"role": "assistant", "content": err})