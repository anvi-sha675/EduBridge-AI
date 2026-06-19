import streamlit as st
from PIL import Image
from audiorecorder import audiorecorder
import io, os
from dotenv import load_dotenv

from translator import to_english, to_native
from gemini_handler import (
    chat_with_gemini, chat_with_groq, chat_with_huggingface,
    analyze_image, analyze_image_with_gemini,
    init_gemini, init_groq,
)
from voice_handler import text_to_speech, speech_to_text_from_mic, get_audio_html
from api_manager import (
    can_use_api, record_usage,
    get_cached, store_cache, get_usage_stats,
    wait_for_rate_limit,
)

load_dotenv()

st.set_page_config(
    page_title="EduBridge AI",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Session state defaults
for k, v in {
    "chat_history": [],
    "offline_mode": False,
    "gemini_ready": bool(os.getenv("GEMINI_API_KEY", "")),
    "groq_ready": bool(os.getenv("GROQ_API_KEY", "")),
    "dark_mode": False,
    "page": "home",
    "last_api_used": "—",
    "cache_hits": 0,
    "debug_log": [],
    # store keys in session so get_answer() can access them
    "gemini_key": os.getenv("GEMINI_API_KEY", ""),
    "groq_key":   os.getenv("GROQ_API_KEY", ""),
    "hf_token":   os.getenv("HF_TOKEN", ""),
    "indictrans_key": os.getenv("INDICTRANS2_KEY", ""),
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

LANGUAGES = ["Hindi","Tamil","Bengali","Telugu","Marathi","Gujarati","Kannada","Odia","Punjabi","Urdu","English"]
TOPICS    = ["General","Mathematics","Science","History","Geography","English Grammar","Hindi","Civics","Environment","Health & Hygiene","Agriculture"]

# ── Theme 
dm = st.session_state.dark_mode
BG       = "#0e0e1a" if dm else "#f5f4fb"
CARD     = "#1a1a2e" if dm else "#ffffff"
TEXT     = "#e0e0f0" if dm else "#1a1a2e"
SUBTEXT  = "#9090b0" if dm else "#5a5a7a"
ACCENT   = "#7c3aed"        # professional violet
ACCENT2  = "#5b21b6"        # deeper violet
ACCENT3  = "#c4b5fd"        # soft violet for dark mode highlights
BORDER   = "#2e2e4a" if dm else "#e2e0f0"
USER_BG  = "linear-gradient(135deg,#5b21b6,#7c3aed)" if dm else "linear-gradient(135deg,#7c3aed,#9333ea)"
BOT_BG   = "#1a1a2e" if dm else "#ffffff"
METER_BG = "#2e2e4a" if dm else "#ede9fe"
HDR_BG   = "linear-gradient(135deg,#1e1b4b,#4c1d95,#7c3aed)" if dm else "linear-gradient(135deg,#4c1d95,#7c3aed,#9333ea)"

st.markdown(f"""
<style>
/* BASE */
html, body,
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="block-container"] {{
    background-color: {BG} !important;
    color: {TEXT} !important;
}}

/* SIDEBAR*/
[data-testid="stSidebar"] {{
    background-color: {CARD} !important;
    border-right: 1px solid {BORDER} !important;
}}
[data-testid="stSidebar"] * {{ color: {TEXT} !important; }}
[data-testid="stSidebar"] .stMarkdown p,
[data-testid="stSidebar"] .stMarkdown span,
[data-testid="stSidebar"] label {{ color: {TEXT} !important; }}

/* All text inputs (API keys, search boxes) */
input, textarea,
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
.stTextInput input,
.stTextArea textarea {{
    background-color: {CARD} !important;
    color: {TEXT} !important;
    border: 1.5px solid {BORDER} !important;
    border-radius: 8px !important;
    caret-color: {ACCENT} !important;
}}
[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {{
    border-color: {ACCENT} !important;
    box-shadow: 0 0 0 2px {'rgba(124,58,237,0.25)' if dm else 'rgba(124,58,237,0.15)'} !important;
    outline: none !important;
}}
[data-testid="stTextInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder {{
    color: {SUBTEXT} !important;
    opacity: 1 !important;
}}

/* Input labels */
[data-testid="stTextInput"] label,
[data-testid="stTextArea"] label,
[data-testid="stSelectbox"] label,
[data-testid="stFileUploader"] label,
.stTextInput label, .stTextArea label,
.stSelectbox label, .stFileUploader label {{
    color: {TEXT} !important;
    font-weight: 600 !important;
}}

/* Selectbox / Dropdown */
[data-testid="stSelectbox"] > div > div,
.stSelectbox > div > div {{
    background-color: {CARD} !important;
    color: {TEXT} !important;
    border: 1.5px solid {BORDER} !important;
    border-radius: 8px !important;
}}
[data-testid="stSelectbox"] svg {{ fill: {TEXT} !important; }}

/* Closed dropdown — selected value text (BaseWeb renders this as nested div/span) */
[data-baseweb="select"] {{
    background-color: {CARD} !important;
}}
[data-baseweb="select"] > div {{
    background-color: {CARD} !important;
    color: {TEXT} !important;
    border-color: {BORDER} !important;
}}
[data-baseweb="select"] div,
[data-baseweb="select"] span,
[data-baseweb="select"] input {{
    color: {TEXT} !important;
}}
/* Single-value text node specifically */
[data-baseweb="select"] [data-testid="stMarkdownContainer"] p,
[data-baseweb="select"] div[class*="singleValue"],
[data-baseweb="select"] div[class*="ValueContainer"] {{
    color: {TEXT} !important;
}}

/* Dropdown options list */
[data-baseweb="select"] ul,
[data-baseweb="popover"] ul,
[data-baseweb="menu"] {{
    background-color: {CARD} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 10px !important;
}}
[data-baseweb="menu"] li,
[data-baseweb="select"] li,
[data-baseweb="menu"] div,
[role="option"] {{
    background-color: {CARD} !important;
    color: {TEXT} !important;
}}
[data-baseweb="menu"] li:hover {{
    background-color: {'#2e2e4a' if dm else '#ede9fe'} !important;
    color: {ACCENT} !important;
}}

/* Toggle switches */
[data-testid="stToggle"] label {{ color: {TEXT} !important; }}
[data-testid="stToggle"] span {{ color: {SUBTEXT} !important; }}

/* Toggle track — active state */
[data-testid="stToggle"] input:checked + div {{
    background-color: {ACCENT} !important;
}}

/* File uploader */
[data-testid="stFileUploader"] {{
    background-color: {CARD} !important;
    border: 2px dashed {BORDER} !important;
    border-radius: 10px !important;
    color: {TEXT} !important;
}}
[data-testid="stFileUploader"] section {{
    background-color: {CARD} !important;
    color: {TEXT} !important;
}}
[data-testid="stFileUploader"] button {{
    background-color: {'#2e2e4a' if dm else '#ede9fe'} !important;
    color: {ACCENT} !important;
    border: 1px solid {ACCENT} !important;
    border-radius: 8px !important;
}}

/* Form submit button & all buttons */
.stButton > button {{
    background-color: {'#2e2e4a' if dm else '#ede9fe'} !important;
    color: {ACCENT} !important;
    border: 1.5px solid {BORDER} !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: all 0.2s !important;
}}
.stButton > button:hover {{
    background-color: {ACCENT} !important;
    color: white !important;
    border-color: {ACCENT} !important;
}}
.stButton > button[kind="primary"] {{
    background: {ACCENT} !important;
    color: white !important;
    border: none !important;
}}
.stButton > button[kind="primary"]:hover {{
    background: {ACCENT2} !important;
}}
[data-testid="stFormSubmitButton"] > button {{
    background: {ACCENT} !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
}}
[data-testid="stFormSubmitButton"] > button:hover {{
    background: {ACCENT2} !important;
}}

/* Form container */
[data-testid="stForm"] {{
    background-color: {CARD} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 12px !important;
    padding: 12px !important;
}}

/* Spinner */
[data-testid="stSpinner"] {{ color: {TEXT} !important; }}
[data-testid="stSpinner"] > div {{ color: {TEXT} !important; }}

/* Alerts — warning / error / success / info */
[data-testid="stAlert"] {{
    background-color: {'#2e2e4a' if dm else '#f5f3ff'} !important;
    border-left-color: {ACCENT} !important;
    color: {TEXT} !important;
    border-radius: 8px !important;
}}
.stAlert > div {{ color: {TEXT} !important; }}

/* Caption */
[data-testid="stCaptionContainer"] p,
.stCaption, small, caption {{
    color: {SUBTEXT} !important;
}}

/* Markdown text */
[data-testid="stMarkdown"] p,
[data-testid="stMarkdown"] li,
[data-testid="stMarkdown"] h1,
[data-testid="stMarkdown"] h2,
[data-testid="stMarkdown"] h3 {{
    color: {TEXT} !important;
}}

/* Metric cards */
[data-testid="stMetric"] {{
    background: {CARD} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 10px !important;
    padding: 10px !important;
}}
[data-testid="stMetricValue"] {{ color: {ACCENT} !important; }}
[data-testid="stMetricLabel"] {{ color: {SUBTEXT} !important; }}

/* Dividers */
hr {{ border-color: {BORDER} !important; }}

/* Audio player */
audio {{
    filter: {'invert(1) hue-rotate(180deg)' if dm else 'none'};
    border-radius: 8px;
    width: 100%;
}}

/* Scrollbar */
::-webkit-scrollbar {{ width: 6px; height: 6px; }}
::-webkit-scrollbar-track {{ background: {BG}; }}
::-webkit-scrollbar-thumb {{
    background: {ACCENT};
    border-radius: 10px;
}}
::-webkit-scrollbar-thumb:hover {{ background: {ACCENT2}; }}

/* Chat bubbles */
.user-bubble {{
    background: {USER_BG}; color:#fff;
    padding:12px 16px; border-radius:18px 18px 4px 18px;
    margin:6px 0 6px auto; max-width:78%; text-align:right;
    box-shadow:0 2px 8px rgba(124,58,237,0.25); font-size:15px;
}}
.bot-bubble {{
    background:{BOT_BG}; color:{TEXT};
    padding:12px 16px; border-radius:18px 18px 18px 4px;
    margin:6px auto 6px 0; max-width:82%;
    border-left:4px solid {ACCENT};
    box-shadow:0 2px 8px rgba(0,0,0,0.08); font-size:15px;
}}

/* Hero banner */
.hero {{
    background:{HDR_BG}; color:white;
    padding:60px 30px; border-radius:20px;
    text-align:center; margin:20px 0 30px 0;
}}
.hero h1 {{ font-size:2.6rem; margin-bottom:10px; }}

/* Feature cards — equal height */
.feat-card {{
    background:{CARD}; border:1px solid {BORDER};
    border-radius:16px; padding:28px 20px;
    text-align:center;
    box-shadow:0 4px 16px rgba(124,58,237,0.10);
    color:{TEXT};
    display: flex; flex-direction: column;
    align-items: center; justify-content: flex-start;
    min-height: 200px;
    transition: transform 0.2s, box-shadow 0.2s;
}}
.feat-card:hover {{
    transform: translateY(-4px);
    box-shadow: 0 8px 24px rgba(124,58,237,0.22);
    border-color: {ACCENT};
}}
.feat-card .card-icon {{ font-size:2.4rem; margin-bottom:12px; }}
.feat-card h3 {{ color:{ACCENT}; margin-bottom:10px; font-size:1rem; font-weight:700; }}
.feat-card p {{ color:{SUBTEXT}; font-size:13px; line-height:1.5; margin:0; }}

/* API usage meters */
.meter-wrap {{
    background:{METER_BG}; border-radius:8px;
    height:10px; margin:4px 0 10px 0; overflow:hidden;
}}
.meter-fill {{ height:100%; border-radius:8px; transition:width 0.4s ease; }}

/* Section title */
.section-title {{
    color:{ACCENT}; font-weight:700;
    border-bottom:2px solid {ACCENT};
    padding-bottom:4px; margin:14px 0 8px 0; font-size:15px;
}}

/* API badges */
.api-badge {{
    display:inline-block; padding:2px 10px;
    border-radius:20px; font-size:11px; font-weight:bold; margin-left:6px;
}}
.badge-gemini      {{ background:{'#3b1f3b' if dm else '#fce7f3'}; color:{'#f0abfc' if dm else '#9d174d'}; }}
.badge-groq        {{ background:{'#2e1f4a' if dm else '#ede9fe'}; color:{'#c4b5fd' if dm else '#5b21b6'}; }}
.badge-huggingface {{ background:{'#3b2e1a' if dm else '#fef3c7'}; color:{'#fcd34d' if dm else '#92400e'}; }}
.badge-offline     {{ background:{'#3b1f1f' if dm else '#fee2e2'}; color:{'#fca5a5' if dm else '#991b1b'}; }}
.badge-cache       {{ background:{'#1a3b2e' if dm else '#d1fae5'}; color:{'#6ee7b7' if dm else '#065f46'}; }}
.badge-none        {{ background:{'#3b1f1f' if dm else '#ffebee'}; color:{'#fca5a5' if dm else '#c62828'}; }}
.badge-error       {{ background:{'#3b1f1f' if dm else '#fee2e2'}; color:{'#fca5a5' if dm else '#991b1b'}; }}

/* Debug box */
.debug-box {{
    background:{CARD}; border:1px solid {BORDER};
    border-radius:8px; padding:10px;
    font-size:12px; font-family:monospace; color:{SUBTEXT};
}}

/* Image upload placeholder */
.upload-placeholder {{
    text-align:center; padding:60px 20px;
    color:{SUBTEXT}; background:{CARD};
    border-radius:12px; border:2px dashed {BORDER};
}}
/* App Brand (top-left logo/name) */
.app-brand {{
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 4px 0 16px 0;
    margin-bottom: 8px;
}}
.app-brand .brand-mark {{
    width: 38px; height: 38px;
    background: {HDR_BG};
    border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.2rem;
    flex-shrink: 0;
    box-shadow: 0 2px 8px rgba(124,58,237,0.3);
}}
.app-brand .brand-text {{
    display: flex;
    flex-direction: column;
    line-height: 1.1;
}}
.app-brand .brand-name {{
    font-size: 1.05rem;
    font-weight: 800;
    color: {TEXT};
    letter-spacing: -0.02em;
}}
.app-brand .brand-tag {{
    font-size: 0.68rem;
    color: {SUBTEXT};
    font-weight: 500;
    letter-spacing: 0.03em;
    text-transform: uppercase;
}}

</style>
""", unsafe_allow_html=True)


def get_answer(question: str, topic: str, language: str, chat_history: list):
    debug = []
    gkey  = st.session_state.get("gemini_key", "")
    qkey  = st.session_state.get("groq_key",   "")
    hfkey = st.session_state.get("hf_token",   "")

    # 1. Cache
    cached = get_cached(question, topic, language)
    if cached:
        st.session_state.cache_hits += 1
        debug.append("✅ Cache hit")
        return cached, "cache", debug

    # 2. No keys at all
    if not gkey and not qkey and not hfkey:
        debug.append("❌ No API keys found")
        return "⚠️ No API key entered. Please add your **Gemini API key** in the sidebar to get answers.", "none", debug

    # 3. Offline forced
    if st.session_state.offline_mode:
        debug.append("📴 Offline mode ON")
        return "📴 **Offline Mode is ON.** Toggle it OFF in the sidebar to get AI answers for any question.", "offline", debug

    last_error = ""

    # 4. Try Gemini
    if gkey:
        can, reason = can_use_api("gemini")
        debug.append(f"Gemini rate: {reason}")
        if can:
            wait_for_rate_limit("gemini")
            debug.append(f"→ Calling Gemini...")
            answer = chat_with_gemini(gkey, question, topic, chat_history)

            if answer:
                debug.append(f"← Gemini: {answer[:120]}")
            else:
                debug.append("← Gemini returned None")
            if answer and not any(answer.startswith(p) for p in ["GEMINI_ERROR","GEMINI_QUOTA","GEMINI_AUTH"]):
                record_usage("gemini", question, answer)
                store_cache(question, topic, answer, language)
                return answer, "gemini", debug
            last_error = answer or "No response"
            if "GEMINI_QUOTA" in answer:
                debug.append("⚠️ Gemini quota exhausted — switching to Groq")
            else:
                debug.append(f"Gemini failed: {answer}")

    # 5. Try Groq
    if qkey:
        can, reason = can_use_api("groq")
        debug.append(f"Groq rate: {reason}")
        if can:
            wait_for_rate_limit("groq")
            debug.append(f"→ Calling Groq...")
            answer = chat_with_groq(qkey, question, topic, chat_history)

            if answer:
                debug.append(f"← Groq: {answer[:120]}")
            else:
                debug.append("← Groq returned None")
            if answer and not any(answer.startswith(p) for p in ["GROQ_ERROR","GROQ_QUOTA"]):
                record_usage("groq", question, answer)
                store_cache(question, language, topic, answer)
                return answer, "groq", debug
            last_error = answer
            debug.append(f"Groq failed: {answer}")

    # 6. Try HuggingFace
    if hfkey:
        can, reason = can_use_api("huggingface")
        debug.append(f"HuggingFace rate: {reason}")
        if can:
            wait_for_rate_limit("huggingface")
            debug.append(f"→ Calling HuggingFace...")
            answer = chat_with_huggingface(hfkey, question, topic)

            if answer:
                debug.append(f"← Hugging Face: {answer[:120]}")
            else:
                debug.append("← Hugging Face returned None")
            if answer and not answer.startswith("HF_ERROR"):
                record_usage("huggingface", question, answer)
                store_cache(question, language, topic, answer)
                return answer, "huggingface", debug
            last_error = answer
            debug.append(f"HuggingFace failed: {answer}")

    # 7. All failed
    debug.append(f"❌ All APIs failed. Last: {last_error}")
    error_msg = f"""❌ **Could not get an answer.**

`{last_error}`

**Quick fixes:**
- Gemini free quota resets daily at midnight — try tomorrow
- Add a **Groq key** as backup → [console.groq.com](https://console.groq.com) (14,400 free req/day)
- Check your API key is correct in the sidebar
- Make sure **Offline Mode** is OFF
"""
    return error_msg, "error", debug


# SIDEBAR

with st.sidebar:

    # App Brand
    st.markdown("""
    <div class="app-brand">
        <div class="brand-mark">🌾</div>
        <div class="brand-text">
            <span class="brand-name">EduBridge AI</span>
            <span class="brand-tag">Rural Learning Platform</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Dark/Light Mode
    st.markdown("### 🎨 Appearance")
    new_dm = st.toggle(
        "🌙 Dark Mode" if not st.session_state.dark_mode else "☀️ Light Mode",
        value=st.session_state.dark_mode,
        key="dm_toggle",
    )
    if new_dm != st.session_state.dark_mode:
        st.session_state.dark_mode = new_dm
        st.rerun()

    st.markdown("---")
    st.markdown("## ⚙️ Settings")
    st.markdown("### 🔑 API Keys")
    st.caption("Paste your keys below. They are saved automatically.")

    # API key inputs 
    new_gemini = st.text_input(
        "🔵 Gemini API Key",
        value=st.session_state.gemini_key,
        type="password",          
        placeholder="AIza...",
        help="Free key → aistudio.google.com",
    )
    new_groq = st.text_input(
        "🟣 Groq API Key (Backup)",
        value=st.session_state.groq_key,
        type="password",
        placeholder="gsk_...",
        help="Free key → console.groq.com",
    )
    new_hf = st.text_input(
        "🟠 HuggingFace Token",
        value=st.session_state.hf_token,
        type="password",
        placeholder="hf_...",
        help="Free → huggingface.co/settings/tokens",
    )
    new_indic = st.text_input(
        "🟢 IndicTrans2 Key (Optional)",
        value=st.session_state.indictrans_key,
        type="password",
        placeholder="Optional...",
        help="Better Indian language translation → ai4bharat.org",
    )

    # Save keys to session_state whenever they change
    if new_gemini != st.session_state.gemini_key:
        st.session_state.gemini_key = new_gemini
        init_gemini(new_gemini)
        st.session_state.gemini_ready = bool(new_gemini)

    if new_groq != st.session_state.groq_key:
        st.session_state.groq_key = new_groq
        st.session_state.groq_ready = bool(new_groq)

    if new_hf != st.session_state.hf_token:
        st.session_state.hf_token = new_hf

    if new_indic != st.session_state.indictrans_key:
        st.session_state.indictrans_key = new_indic

    st.markdown("---")
    st.markdown("### 🌍 Language & Subject")
    selected_lang  = st.selectbox("Your Language", LANGUAGES, index=0)
    selected_topic = st.selectbox("Subject / Topic", TOPICS, index=0)

    st.markdown("---")
    st.markdown("### 📶 Mode")
    offline_mode = st.toggle("Offline Mode", value=st.session_state.offline_mode)
    st.session_state.offline_mode = offline_mode

    st.markdown("---")
    st.markdown("### 🔊 Voice")
    enable_tts = st.toggle("Read Answers Aloud", value=True)

    st.markdown("---")
    st.markdown("### 📊 API Usage Today")
    stats = get_usage_stats()
    for api_name, color in [("gemini","#4285f4"),("groq","#9c27b0"),("huggingface","#ff9800")]:
        s = stats.get(api_name, {})
        pct = min(s["requests_pct"], 100)
        bar_color = "#f44336" if pct > 80 else "#ff9800" if pct > 50 else color
        st.markdown(f"**{api_name.capitalize()}** — {s['requests_today']}/{s['rpd_limit']}")
        st.markdown(f'<div class="meter-wrap"><div class="meter-fill" style="width:{pct}%;background:{bar_color};"></div></div>', unsafe_allow_html=True)

    c = stats["cache"]
    st.markdown(f"**Cache** — {c['size']}/{c['max']} ({st.session_state.cache_hits} hits)")
    st.markdown(f'<div class="meter-wrap"><div class="meter-fill" style="width:{c["pct"]}%;background:#4CAF50;"></div></div>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 🔧 Status")
    st.markdown(f"{'✅' if st.session_state.gemini_ready else '❌'} Gemini AI")
    st.markdown(f"{'✅' if st.session_state.groq_ready   else '⚠️'} Groq (backup)")
    st.markdown(f"{'✅' if st.session_state.hf_token     else '❌'} HuggingFace")
    st.markdown(f"{'✅' if st.session_state.indictrans_key else '⚠️'} IndicTrans2")
    st.markdown(f"{'📴' if offline_mode else '🟢'} {'Offline' if offline_mode else 'Online'}")
    st.markdown(f"**Last API:** `{st.session_state.last_api_used}`")

    st.markdown("---")
    show_debug = st.toggle("🐛 Show Debug Log", value=False)

    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.chat_history = []
        st.session_state.debug_log = []
        st.rerun()
    if st.button("🏠 Home", use_container_width=True):
        st.session_state.page = "home"
        st.rerun()


# PAGE: HOME
if st.session_state.page == "home":
    st.markdown(f"""
    <div class="hero">
        <h1>Multilingual Educational Assistant for Rural Students</h1>
        <p>Ask questions in your language • Analyze images • Listen to answers</p>
        <p style="font-size:0.9rem; opacity:0.7;">Gemini AI · Groq · IndicTrans2 · HuggingFace</p>
    </div>
    """, unsafe_allow_html=True)

    c1,c2,c3,c4 = st.columns(4)
    for col, icon, title, desc in zip(
        [c1,c2,c3,c4],
        ["💬","📸","🎙️","📴"],
        ["Multilingual Chat","Image Analysis","Voice Input","Offline Mode"],
        ["Ask in Hindi, Tamil, Bengali and 8 more languages",
         "Upload textbook/blackboard photos — AI explains them",
         "Speak your question directly — no typing needed",
         "Basic answers work without internet connection"],
    ):
        with col:
            st.markdown(f"""
            <div class="feat-card">
                <div class="card-icon">{icon}</div>
                <h3>{title}</h3>
                <p>{desc}</p>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    col_l, col_c, col_r = st.columns([1,2,1])
    with col_c:
        if st.button("💬 Start Chat", use_container_width=True, type="primary"):
            st.session_state.page = "chat"
            st.rerun()
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("📸 Analyze an Image", use_container_width=True):
            st.session_state.page = "image"
            st.rerun()

    st.markdown("---")
    m1,m2,m3,m4 = st.columns(4)
    m1.metric("Languages","11")
    m2.metric("Subjects","11")
    m3.metric("Input Modes","3")
    m4.metric("API Layers","3")


# PAGE: CHAT
elif st.session_state.page == "chat":

    if st.button("← Back to Home"):
        st.session_state.page = "home"
        st.rerun()

    st.markdown(f"<h2 style='color:{ACCENT}'>💬 Chat in {selected_lang}</h2>", unsafe_allow_html=True)

    # Warn if no key
    if not st.session_state.gemini_key and not st.session_state.groq_key:
        st.warning("⚠️ No API key entered! Go to the sidebar and paste your **Gemini API key** to get answers.")

    col_chat, col_info = st.columns([3,1])

    with col_chat:
        # Chat history
        if not st.session_state.chat_history:
            st.markdown(f"""
            <div style="text-align:center;padding:50px 20px;color:{SUBTEXT};">
                <div style="font-size:3rem;"></div>
                <h3>Namaste! Hello!</h3>
                <p>Ask me <b>anything</b> in <b>{selected_lang}</b>.</p>
                <p style="margin-top:16px;font-size:13px;">
                    Try: <i>What is a spaceship?</i><br>
                    या: <i>प्रकाश संश्लेषण क्या है?</i><br>
                    Try: <i>Explain Newton's laws</i>
                </p>
            </div>
            """, unsafe_allow_html=True)
        else:
            for msg in st.session_state.chat_history:
                if msg["role"] == "user":
                    st.markdown(f'<div class="user-bubble">🧑‍🎓 {msg["content"]}</div>', unsafe_allow_html=True)
                else:
                    api_used = msg.get("api","")
                    badge = f'<span class="api-badge badge-{api_used}">{api_used}</span>' if api_used else ""
                    st.markdown(f'<div class="bot-bubble">🤖 {msg["content"]}{badge}</div>', unsafe_allow_html=True)
                    if msg.get("audio"):
                        st.markdown(get_audio_html(msg["audio"]), unsafe_allow_html=True)

        # Debug log
        if show_debug and st.session_state.debug_log:
            st.markdown(f'<p class="section-title"> Debug Log</p>', unsafe_allow_html=True)
            st.markdown(f'<div class="debug-box">' + "<br>".join(st.session_state.debug_log[-20:]) + '</div>', unsafe_allow_html=True)

        st.markdown("---")

        # Voice input
        st.markdown(f'<p class="section-title">🎙️ Speak Your Question</p>', unsafe_allow_html=True)
        audio_segment = audiorecorder("🎙️ Press to Speak","⏹️ Stop Recording","",key="mic_recorder")
        voice_text = ""
        if len(audio_segment) > 0:
            buf = io.BytesIO()
            audio_segment.export(buf, format="wav")
            st.audio(buf.getvalue(), format="audio/wav")
            with st.spinner("🎙️ Recognizing..."):
                ok, result = speech_to_text_from_mic(audio_segment, selected_lang)
            if ok:
                voice_text = result
                st.success(f"✅ Recognized: **{voice_text}**")
            else:
                st.error(f"❌ {result}")

        # Text input
        st.markdown(f'<p class="section-title">⌨️ Type Your Question</p>', unsafe_allow_html=True)
        with st.form("chat_form", clear_on_submit=True):
            user_input = st.text_area(
                "Question", value=voice_text,
                placeholder="Ask anything — spaceships, history, math, science...",
                height=80, label_visibility="collapsed",
            )
            submit = st.form_submit_button("Send", use_container_width=True, type="primary")

        if submit and user_input.strip():
            question = user_input.strip()
            st.session_state.chat_history.append({"role":"user","content":question})

            with st.spinner("🤔 Getting answer..."):
                # Translate to English if needed
                english_q = question
                if selected_lang != "English" and not st.session_state.offline_mode:
                    if st.session_state.hf_token or st.session_state.indictrans_key:
                        translated = to_english(question, selected_lang, st.session_state.indictrans_key, st.session_state.hf_token)
                        if translated:
                            english_q = translated
                        else:
                            english_q = question

                # Get answer
                english_ans, api_used, debug = get_answer(
                    english_q, selected_topic, selected_lang,
                    st.session_state.chat_history
                )
                st.session_state.last_api_used = api_used
                st.session_state.debug_log.extend(debug)
                st.session_state.debug_log = st.session_state.debug_log[-200:]

                # Translate back
                final_ans = english_ans
                if selected_lang != "English" and st.session_state.hf_token and api_used not in ["offline","none"]:
                    final_ans = to_native(english_ans, selected_lang, st.session_state.indictrans_key, st.session_state.hf_token)

                # TTS
                try:
                    audio_bytes = text_to_speech(final_ans, selected_lang) if enable_tts else None
                except Exception:
                    audio_bytes = None

            st.session_state.chat_history.append({
                "role":"assistant","content":final_ans,
                "audio":audio_bytes,"api":api_used,
            })
            st.rerun()

    with col_info:
        st.markdown(f'<p class="section-title">📊 Session</p>', unsafe_allow_html=True)
        total = len(st.session_state.chat_history)
        asked = sum(1 for m in st.session_state.chat_history if m["role"]=="user")
        st.metric("Messages", total)
        st.metric("Questions", asked)
        st.metric("Cache Hits", st.session_state.cache_hits)
        st.metric("Last API", st.session_state.last_api_used)

        st.markdown("---")
        st.markdown(f'<p class="section-title">💡 Tips</p>', unsafe_allow_html=True)
        st.caption("• Ask anything — no topic limit online")
        st.caption("• Offline mode = limited topics only")
        st.caption("• Cache saves repeated questions")
        st.caption("• Enable debug log to see API calls")


# PAGE: IMAGE
elif st.session_state.page == "image":

    if st.button("← Back to Home"):
        st.session_state.page = "home"
        st.rerun()

    st.markdown(f"<h2 style='color:{ACCENT}'>📸 Image Analysis</h2>", unsafe_allow_html=True)

    col1, col2 = st.columns([1,1])
    with col1:
        uploaded_image = st.file_uploader("📤 Upload Image", type=["jpg","jpeg","png","webp","bmp"])
        if uploaded_image:
            image = Image.open(uploaded_image)
            st.image(image, caption="Uploaded Image", use_container_width=True)

    with col2:
        if uploaded_image:
            image_question = st.text_area(
                f"❓ Question in {selected_lang} (optional)",
                placeholder="What is shown?\nExplain this diagram.",
                height=100,
            )
            if st.button("🔍 Analyze Image", use_container_width=True, type="primary"):
                groq_key = st.session_state.get("groq_key", "")
                hf_key   = st.session_state.get("hf_token", "")

                if not groq_key and not hf_key:
                    st.error("Please add a **Groq key** or **HuggingFace token** in the sidebar to analyze images.")
                elif offline_mode:
                    st.warning("Image analysis needs internet. Turn off Offline Mode.")
                else:
                    with st.spinner("🔍 Analyzing image via Groq Vision + HuggingFace..."):
                        eng_q = ""
                        if image_question and image_question.strip() and selected_lang != "English":
                            eng_q = to_english(image_question.strip(), selected_lang, st.session_state.indictrans_key, hf_key)
                        elif image_question and image_question.strip():
                            eng_q = image_question.strip()

                        eng_ans = analyze_image(
                            image=image,
                            question=eng_q,
                            topic=selected_topic,
                            groq_key=groq_key,
                            hf_token=hf_key,
                        )

                        final_ans = eng_ans
                        if selected_lang != "English" and (
                        st.session_state.indictrans_key or hf_key
                    ):
                            final_ans = to_native(eng_ans, selected_lang, st.session_state.indictrans_key, hf_key)

                    st.markdown(f'<div class="bot-bubble">🤖 {final_ans}</div>', unsafe_allow_html=True)
                    if enable_tts:
                        audio = text_to_speech(final_ans, selected_lang)
                        if audio:
                            st.markdown(get_audio_html(audio), unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div style="text-align:center;padding:60px 20px;color:{SUBTEXT};
                background:{CARD};border-radius:12px;border:2px dashed {BORDER};">
                <div style="font-size:3rem;">📸</div>
                <h3>Upload an Image</h3>
                <p>📚 Textbook pages &nbsp;|&nbsp; 🖊️ Blackboard notes</p>
                <p>📊 Diagrams &nbsp;|&nbsp; ✏️ Handwritten notes &nbsp;|&nbsp; 🗺️ Maps</p>
            </div>
            """, unsafe_allow_html=True)

# Footer
st.markdown("---")
st.markdown(f'<div style="text-align:center;color:{SUBTEXT};font-size:12px;"> Rural Student AI Chatbot | Built for Rural India | Gemini · Groq · IndicTrans2 · HuggingFace</div>', unsafe_allow_html=True)