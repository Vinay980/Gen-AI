import html
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import OllamaLLM


# ============================================================
# 1. CONFIGURATION
# ============================================================

load_dotenv()

APP_NAME = "Nexus"
MODEL_NAME = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
DB_PATH = "nexus_memory.db"

st.set_page_config(
    page_title=f"{APP_NAME} AI",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Optional LangSmith tracing
if os.getenv("LANGCHAIN_API_KEY"):
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = os.getenv("LANGCHAIN_API_KEY")
    if os.getenv("LANGCHAIN_PROJECT"):
        os.environ["LANGCHAIN_PROJECT"] = os.getenv("LANGCHAIN_PROJECT")


# ============================================================
# 2. DATABASE LAYER
# ============================================================

@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS folders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                folder_id INTEGER,
                is_pinned INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(folder_id) REFERENCES folders(id) ON DELETE SET NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE
            )
        """)


def create_folder(name):
    name = name.strip()
    if not name:
        return False, "Folder name cannot be empty."
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO folders (name, created_at) VALUES (?, ?)",
                (name, datetime.now().isoformat()),
            )
        return True, "Folder created."
    except sqlite3.IntegrityError:
        return False, "A folder with that name already exists."


def get_folders():
    with get_connection() as conn:
        return conn.execute("SELECT * FROM folders ORDER BY name").fetchall()


def create_chat(title="New Chat"):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO chats (title, created_at, updated_at) VALUES (?, ?, ?)",
            (title, now, now),
        )
        return cursor.lastrowid


def get_chats(search=""):
    query = """
        SELECT chats.*, folders.name AS folder_name
        FROM chats
        LEFT JOIN folders ON chats.folder_id = folders.id
    """
    params = []
    if search:
        query += " WHERE chats.title LIKE ?"
        params.append(f"%{search}%")
    query += " ORDER BY chats.is_pinned DESC, chats.updated_at DESC"

    with get_connection() as conn:
        return conn.execute(query, params).fetchall()


def get_chat(chat_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM chats WHERE id = ?", (chat_id,)
        ).fetchone()


def get_messages(chat_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM messages WHERE chat_id = ? ORDER BY id ASC",
            (chat_id,),
        ).fetchall()


def save_message(chat_id, role, content):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO messages (chat_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (chat_id, role, content, now),
        )
        conn.execute(
            "UPDATE chats SET updated_at = ? WHERE id = ?",
            (now, chat_id),
        )


def update_chat_title(chat_id, title):
    with get_connection() as conn:
        conn.execute(
            "UPDATE chats SET title = ? WHERE id = ?",
            (title.strip()[:80], chat_id),
        )


def toggle_pin(chat_id):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE chats
            SET is_pinned = CASE WHEN is_pinned = 1 THEN 0 ELSE 1 END
            WHERE id = ?
            """,
            (chat_id,),
        )


def move_chat(chat_id, folder_id):
    with get_connection() as conn:
        conn.execute(
            "UPDATE chats SET folder_id = ? WHERE id = ?",
            (folder_id, chat_id),
        )


def delete_chat(chat_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))


initialize_database()


# ============================================================
# 3. SESSION STATE
# ============================================================

defaults = {
    "active_chat_id": None,
    "search_query": "",
    "show_folder_form": False,
    "pending_response": False,
    "show_rename": False,
    "folder_filter": None,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


def start_new_chat():
    st.session_state.active_chat_id = None
    st.session_state.pending_response = False
    st.session_state.show_rename = False
    st.session_state.folder_filter = None


def submit_first_message(prompt_text):
    clean_title = prompt_text.strip().replace("\n", " ")
    title = clean_title[:45] + "..." if len(clean_title) > 45 else clean_title
    chat_id = create_chat(title)
    save_message(chat_id, "human", prompt_text.strip())
    st.session_state.active_chat_id = chat_id
    st.session_state.pending_response = True
    st.rerun()


# ============================================================
# 4. OLLAMA MODEL & CHAIN
# ============================================================

@st.cache_resource
def load_llm():
    return OllamaLLM(model=MODEL_NAME, temperature=0.7)


prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """
        You are Nexus, a helpful, clear, and conversational AI assistant.

        Give accurate, well-structured answers.
        Explain technical concepts in simple, practical language.
        If you do not know something, say so directly.

        Previous conversation:
        {history}
        """,
    ),
    ("human", "{question}"),
])

try:
    llm = load_llm()
    chain = prompt | llm | StrOutputParser()
    llm_error = None
except Exception as e:
    chain = None
    llm_error = str(e)


# ============================================================
# 5. GEMINI-STYLE CSS & SMOOTH TRANSITIONS
# ============================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {
    --bg: #131314;
    --sidebar: #1e1f20;
    --surface: #1e1f20;
    --surface-hover: #282a2c;
    --border: rgba(255, 255, 255, 0.08);
    --prompt-border: rgba(255, 255, 255, 0.1);
    --prompt-focus-border: rgba(168, 199, 250, 0.45);
    --text: #e3e3e3;
    --muted: #c4c7c5;
    --subtle: #8e918f;
    --gemini-gradient: linear-gradient(74deg, #4285f4 0%, #9b72cb 45%, #d96570 100%);
    --ease-smooth: cubic-bezier(0.22, 1, 0.36, 1);
}

/* KEYFRAME ANIMATIONS */
@keyframes fadeSlideUp {
    from {
        opacity: 0;
        transform: translateY(16px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

@keyframes barFloatIn {
    from {
        opacity: 0;
        transform: translateY(22px) scale(0.985);
    }
    to {
        opacity: 1;
        transform: translateY(0) scale(1);
    }
}

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
}

.stApp {
    background-color: var(--bg);
    color: var(--text);
}

[data-testid="stHeader"] {
    background: transparent !important;
}

.block-container {
    max-width: 820px;
    padding: 0.75rem 1.5rem 7rem 1.5rem;
}

/* SIDEBAR */
[data-testid="stSidebar"] {
    background-color: var(--sidebar);
    border-right: none;
}

[data-testid="stSidebar"] > div:first-child {
    padding: 1.25rem 0.9rem;
}

.sidebar-section {
    color: var(--muted);
    font-size: 12px;
    font-weight: 600;
    margin: 22px 0 8px 10px;
}

[data-testid="stSidebar"] .stButton > button {
    justify-content: flex-start;
    text-align: left;
    min-height: 38px;
    padding: 0.45rem 0.9rem;
    border-radius: 999px;
    border: none;
    background: transparent;
    color: var(--text);
    font-size: 14px;
    font-weight: 500;
    transition: background 0.18s var(--ease-smooth), color 0.18s var(--ease-smooth);
}

[data-testid="stSidebar"] .stButton > button:hover {
    background: var(--surface-hover);
    color: #ffffff;
}

[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: #1a1a1c;
    color: var(--muted);
    border: 1px solid var(--border);
    padding: 0.6rem 1.1rem;
    margin-bottom: 12px;
}

[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {
    background: #282a2c;
    color: var(--text);
}

/* MINIMAL TOP NAVBAR (NO HAMBURGER) */
.gemini-navbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 4px 16px;
}

.gemini-brand {
    display: flex;
    align-items: center;
    gap: 10px;
}

.gemini-sparkle {
    font-size: 20px;
    background: var(--gemini-gradient);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    line-height: 1;
}

.gemini-title {
    color: var(--text);
    font-size: 20px;
    font-weight: 500;
    letter-spacing: -0.3px;
}

.gemini-model-tag {
    padding: 4px 10px;
    border-radius: 8px;
    background: var(--surface);
    color: var(--muted);
    font-size: 12px;
    font-weight: 500;
}

/* CENTERED WELCOME HERO */
.gemini-welcome {
    padding: clamp(90px, 18vh, 165px) 4px 28px;
    text-align: center;
    animation: fadeSlideUp 0.45s var(--ease-smooth) both;
}

.gemini-greeting {
    margin: 0 !important;
    padding: 0 !important;
    font-size: clamp(32px, 4.5vw, 44px) !important;
    font-weight: 600 !important;
    line-height: 1.2 !important;
    letter-spacing: -1.2px !important;
    background: var(--gemini-gradient);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    display: inline-block;
}

.gemini-subgreeting {
    margin: 8px 0 0 0 !important;
    font-size: 16px !important;
    font-weight: 400 !important;
    color: var(--subtle) !important;
}

/* ============================================================
   UNIFIED SEARCH BAR UI (MIDDLE BAR + BOTTOM CHAT INPUT)
   ============================================================ */

/* Make Streamlit's bottom bar container match the centered layout */
div[data-testid="stBottom"] {
    background: linear-gradient(180deg, rgba(19, 19, 20, 0) 0%, #131314 35%) !important;
    padding-bottom: 18px !important;
}

div[data-testid="stBottom"] > div {
    max-width: 820px !important;
    margin: 0 auto !important;
    padding: 0 1.5rem !important;
}

/* Exact same pill container for both middle form and bottom chat input */
.block-container div[data-testid="stForm"],
div[data-testid="stChatInput"] {
    width: 100% !important;
    max-width: 760px !important;
    margin: 0 auto !important;
    min-height: 58px !important;
    padding: 6px 10px 6px 20px !important;
    background-color: var(--surface) !important;
    border: 1px solid var(--prompt-border) !important;
    border-radius: 29px !important;
    box-shadow: 0 4px 22px rgba(0, 0, 0, 0.28) !important;
    display: flex !important;
    align-items: center !important;
    box-sizing: border-box !important;
    transition:
        background-color 0.25s var(--ease-smooth),
        border-color 0.25s var(--ease-smooth),
        box-shadow 0.25s var(--ease-smooth);
}

.block-container div[data-testid="stForm"] {
    margin-bottom: 22px !important;
    animation: barFloatIn 0.5s var(--ease-smooth) 0.06s both;
}

div[data-testid="stChatInput"] {
    animation: barFloatIn 0.4s var(--ease-smooth) both;
}

.block-container div[data-testid="stForm"]:focus-within,
div[data-testid="stChatInput"]:focus-within {
    background-color: var(--surface-hover) !important;
    border-color: var(--prompt-focus-border) !important;
    box-shadow: 0 6px 28px rgba(66, 133, 244, 0.14) !important;
}

/* Remove inner borders/backgrounds on both inputs */
.block-container div[data-testid="stForm"] > div,
div[data-testid="stChatInput"] > div,
.block-container div[data-testid="stForm"] .stTextInput > div > div,
div[data-testid="stChatInput"] [data-baseweb="textarea"] {
    width: 100% !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

.block-container div[data-testid="stForm"] .stTextInput input,
div[data-testid="stChatInput"] textarea {
    background: transparent !important;
    border: none !important;
    color: var(--text) !important;
    font-size: 15.5px !important;
    line-height: 1.5 !important;
    padding: 10px 4px !important;
    min-height: 42px !important;
}

/* Exact same 42px circular send button on both bars */
.block-container div[data-testid="stForm"] button[kind="primaryFormSubmit"],
.block-container div[data-testid="stForm"] button[kind="secondaryFormSubmit"],
button[data-testid="stChatInputSubmitButton"] {
    width: 42px !important;
    height: 42px !important;
    min-height: 42px !important;
    min-width: 42px !important;
    padding: 0 !important;
    margin-left: auto !important;
    border-radius: 50% !important;
    background: #2f3134 !important;
    color: #e3e3e3 !important;
    border: none !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    transition: background 0.2s var(--ease-smooth), transform 0.2s var(--ease-smooth) !important;
}

.block-container div[data-testid="stForm"] button[kind="primaryFormSubmit"]:hover,
.block-container div[data-testid="stForm"] button[kind="secondaryFormSubmit"]:hover,
button[data-testid="stChatInputSubmitButton"]:hover {
    background: #4285f4 !important;
    color: #ffffff !important;
    transform: scale(1.06);
}

/* SUGGESTION CHIPS */
.block-container .stButton > button {
    min-height: 40px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--muted);
    font-size: 13.5px;
    font-weight: 500;
    padding: 8px 16px;
    transition: all 0.2s var(--ease-smooth);
    animation: fadeSlideUp 0.5s var(--ease-smooth) 0.12s both;
}

.block-container .stButton > button:hover {
    background: var(--surface-hover);
    color: #ffffff;
    border-color: rgba(255, 255, 255, 0.14);
    transform: translateY(-1px);
}

/* CHAT HEADER */
.chat-header-title {
    font-size: 18px;
    font-weight: 500;
    color: var(--text);
    padding: 8px 0;
    animation: fadeSlideUp 0.35s var(--ease-smooth) both;
}

/* CHAT MESSAGES */
div[data-testid="stChatMessage"] {
    background: transparent;
    border: none;
    padding: 14px 8px;
    margin-bottom: 4px;
    animation: fadeSlideUp 0.35s var(--ease-smooth) both;
}

div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {
    font-size: 15.5px;
    line-height: 1.75;
    color: var(--text);
}

/* SIDEBAR & POPOVER INPUTS */
[data-testid="stSidebar"] .stTextInput input,
.stSelectbox div[data-baseweb="select"] {
    background: #131314;
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 12px;
}

hr {
    border-color: var(--border);
}

footer, #MainMenu {
    visibility: hidden;
}

@media (max-width: 768px) {
    .block-container {
        padding: 0.75rem 1rem 6rem;
    }
    .gemini-welcome {
        padding-top: 64px;
    }
}
</style>
""", unsafe_allow_html=True)


# ============================================================
# 6. MINIMAL TOP NAVBAR (NO HAMBURGER)
# ============================================================

nav_left, nav_right = st.columns([5, 1.4], vertical_alignment="center")

safe_model = html.escape(MODEL_NAME)

with nav_left:
    st.markdown(
        f"""
        <div class="gemini-navbar">
            <div class="gemini-brand">
                <span class="gemini-sparkle">✦</span>
                <span class="gemini-title">{APP_NAME}</span>
                <span class="gemini-model-tag">{safe_model}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with nav_right:
    if st.button("＋ New chat", use_container_width=True):
        start_new_chat()
        st.rerun()


# ============================================================
# 7. SIDEBAR
# ============================================================

with st.sidebar:
    if st.button("＋  New chat", use_container_width=True, type="primary"):
        start_new_chat()
        st.rerun()

    st.text_input(
        "Search",
        placeholder="Search chats",
        key="search_query",
        label_visibility="collapsed",
    )

    # FOLDERS
    st.markdown('<div class="sidebar-section">Folders</div>', unsafe_allow_html=True)

    if st.button("＋  New folder", use_container_width=True):
        st.session_state.show_folder_form = not st.session_state.show_folder_form

    if st.session_state.show_folder_form:
        with st.form("folder_form", clear_on_submit=True):
            folder_name = st.text_input("Folder name", placeholder="GenAI Projects")
            submitted = st.form_submit_button("Create", use_container_width=True)
            if submitted:
                success, message = create_folder(folder_name)
                if success:
                    st.success(message)
                    st.session_state.show_folder_form = False
                    st.rerun()
                else:
                    st.error(message)

    folders = get_folders()
    all_unfiltered_chats = get_chats()

    for folder in folders:
        folder_count = sum(
            1 for chat in all_unfiltered_chats
            if chat["folder_id"] == folder["id"]
        )
        is_selected = st.session_state.folder_filter == folder["id"]
        icon = "▾" if is_selected else "▸"
        if st.button(
            f"{icon}  {folder['name']} ({folder_count})",
            key=f"folder_{folder['id']}",
            use_container_width=True,
        ):
            st.session_state.folder_filter = None if is_selected else folder["id"]
            st.rerun()

    if st.session_state.folder_filter is not None:
        if st.button("Show all chats", use_container_width=True):
            st.session_state.folder_filter = None
            st.rerun()

    # CHAT HISTORY
    all_chats = get_chats(st.session_state.search_query)
    if st.session_state.folder_filter is not None:
        all_chats = [
            chat for chat in all_chats
            if chat["folder_id"] == st.session_state.folder_filter
        ]

    pinned_chats = [chat for chat in all_chats if chat["is_pinned"]]
    recent_chats = [chat for chat in all_chats if not chat["is_pinned"]]

    if pinned_chats:
        st.markdown('<div class="sidebar-section">Pinned</div>', unsafe_allow_html=True)
        for chat in pinned_chats:
            if st.button(
                f"📌  {chat['title']}",
                key=f"pin_{chat['id']}",
                use_container_width=True,
            ):
                st.session_state.active_chat_id = chat["id"]
                st.rerun()

    st.markdown('<div class="sidebar-section">Recent</div>', unsafe_allow_html=True)

    if not recent_chats and not pinned_chats:
        st.caption("No recent chats")

    for chat in recent_chats:
        if st.button(
            f"💬  {chat['title']}",
            key=f"history_{chat['id']}",
            use_container_width=True,
        ):
            st.session_state.active_chat_id = chat["id"]
            st.rerun()

    st.divider()
    st.caption(f"Local Ollama · {MODEL_NAME}")


# ============================================================
# 8. CHAT HEADER & OPTIONS
# ============================================================

active_chat_id = st.session_state.active_chat_id
active_chat = get_chat(active_chat_id) if active_chat_id else None

if active_chat_id and not active_chat:
    st.session_state.active_chat_id = None
    active_chat_id = None

if active_chat:
    header_left, header_right = st.columns([5, 1.5], vertical_alignment="center")

    with header_left:
        safe_title = html.escape(active_chat["title"])
        st.markdown(
            f'<div class="chat-header-title">{safe_title}</div>',
            unsafe_allow_html=True,
        )

    with header_right:
        with st.popover("Options", use_container_width=True):
            pin_label = "Unpin" if active_chat["is_pinned"] else "Pin"
            if st.button(pin_label, use_container_width=True):
                toggle_pin(active_chat_id)
                st.rerun()

            if st.button("Rename", use_container_width=True):
                st.session_state.show_rename = True

            if st.button("Delete", use_container_width=True):
                delete_chat(active_chat_id)
                st.session_state.active_chat_id = None
                st.rerun()

            folder_options = {
                "Unfiled": None,
                **{folder["name"]: folder["id"] for folder in folders},
            }
            selected_folder = st.selectbox("Move to folder", list(folder_options.keys()))
            if st.button("Move", use_container_width=True):
                move_chat(active_chat_id, folder_options[selected_folder])
                st.rerun()

    if st.session_state.show_rename:
        with st.form("rename_form"):
            new_title = st.text_input("Rename chat", value=active_chat["title"])
            c1, c2 = st.columns(2)
            with c1:
                if st.form_submit_button("Save", use_container_width=True):
                    if new_title.strip():
                        update_chat_title(active_chat_id, new_title)
                        st.session_state.show_rename = False
                        st.rerun()
            with c2:
                if st.form_submit_button("Cancel", use_container_width=True):
                    st.session_state.show_rename = False
                    st.rerun()


# ============================================================
# 9. MESSAGES OR CENTERED WELCOME SEARCH BAR
# ============================================================

question = None

if active_chat:
    messages = get_messages(active_chat_id)
    for message in messages:
        is_user = message["role"] in ("human", "user")
        avatar = "👤" if is_user else "✨"
        with st.chat_message("user" if is_user else "assistant", avatar=avatar):
            st.markdown(message["content"])

    # Bottom chat input (same shape/size as the middle bar)
    question = st.chat_input("Ask Nexus")

else:
    st.markdown(
        """
        <div class="gemini-welcome">
            <h1 class="gemini-greeting">Where should we start?</h1>
            <p class="gemini-subgreeting">What can I help you with today?</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("center_prompt_form", clear_on_submit=True):
        input_col, btn_col = st.columns([11, 1], vertical_alignment="center")
        with input_col:
            center_query = st.text_input(
                "Ask Nexus",
                placeholder="Ask Nexus",
                label_visibility="collapsed",
            )
        with btn_col:
            send_clicked = st.form_submit_button("↑")

        if send_clicked and center_query.strip():
            submit_first_message(center_query)

    suggestions = [
        ("Explain a concept", "Explain how vector embeddings work in simple terms."),
        ("Debug code", "Help me debug a Python or LangChain issue."),
        ("Brainstorm ideas", "Give me 3 practical GenAI project ideas I can build with Ollama."),
        ("Learning roadmap", "Create a step-by-step GenAI engineering learning roadmap."),
    ]

    cols = st.columns(4)
    for index, (label, prompt_text) in enumerate(suggestions):
        with cols[index]:
            if st.button(label, key=f"suggestion_{index}", use_container_width=True):
                submit_first_message(prompt_text)


# ============================================================
# 10. PROCESS QUESTION & STREAM RESPONSE
# ============================================================

trigger_reply = False
reply_question = None

# Case 1: First message just transitioned from the centered search bar
if st.session_state.pending_response and active_chat_id:
    st.session_state.pending_response = False
    all_msgs = get_messages(active_chat_id)
    if all_msgs:
        reply_question = all_msgs[-1]["content"]
        trigger_reply = True

# Case 2: Follow-up message from the bottom chat input
elif question and active_chat_id:
    save_message(active_chat_id, "human", question)
    with st.chat_message("user", avatar="👤"):
        st.markdown(question)
    reply_question = question
    trigger_reply = True

if trigger_reply and reply_question:
    if chain is None:
        st.error(f"Unable to initialize Ollama: {llm_error}")
        st.stop()

    previous_messages = get_messages(active_chat_id)[:-1]
    history_lines = [
        f"{'User' if m['role'] in ('human', 'user') else 'Assistant'}: {m['content']}"
        for m in previous_messages[-12:]
    ]
    history = "\n".join(history_lines) if history_lines else "No previous conversation."

    with st.chat_message("assistant", avatar="✨"):
        try:
            response = st.write_stream(
                chain.stream({
                    "history": history,
                    "question": reply_question,
                })
            )
            save_message(active_chat_id, "ai", response)
            st.rerun()
        except Exception as e:
            st.error(f"Unable to generate response: {e}")