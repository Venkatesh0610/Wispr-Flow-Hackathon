import base64
import html
import json
import uuid
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from langchain_core.messages import HumanMessage
from pydantic import ValidationError

from config.settings import settings
from database.db import init_db
from database.repository import InterviewRepository
from agent.graph import interview_graph
from interview_history import (
    INTERVIEW_EVENT_TYPES,
    format_ist_timestamp,
    group_interview_events,
    group_interview_turns,
)
from interview_profile import (
    DIFFICULTIES,
    InterviewProfile,
    build_known_role_skill_question,
    build_interview_intro,
    build_readiness_fallback,
    build_role_skill_question_fallback,
    build_role_skill_question_prompt,
    build_voice_setup_question,
    classify_readiness_intent,
    format_experience,
    parse_difficulty_with_classifier,
    is_negative_confirmation,
    is_profile_confirmation,
    is_repeat_question_request,
    normalize_experience_input,
    parse_experience_years,
    parse_language,
    parse_profile_correction,
    parse_spoken_number,
)
from llm.model import get_llm
from voice.tts import (
    VOICE_OPTIONS_BY_LANGUAGE,
    default_voice_for_language,
    normalize_speech_text,
    synthesize_speech,
)
from report_ui import render_interview_report
from topic_learning import render_topic_learning_page
from home_page import render_home_page
from career_story_coach import render_career_story_coach_page


# -----------------------------------------------------------------------------
# PAGE + DATABASE
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="VoiceLearn AI",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_db()

VOICE_INPUT_DIR = Path(__file__).parent / "components" / "voice_input"
VOICE_INPUT_HTML = VOICE_INPUT_DIR / "index.html"

if not VOICE_INPUT_HTML.exists():
    st.error(f"Voice component file not found: {VOICE_INPUT_HTML}")
    st.stop()

voice_answer_component = components.declare_component(
    "voice_answer_idle_submit",
    path=str(VOICE_INPUT_DIR),
)


def _focus_interview_textarea(nonce: int, delay_ms: int = 160) -> None:
    """Places the cursor automatically inside the native Mock Interview textarea."""
    st.html(
        f"""
        <script>
        (function() {{
            const nonce = "{nonce}";
            const doc = document;

            function focusInterviewBox() {{
                const inputs = Array.from(
                    doc.querySelectorAll("textarea")
                ).filter((el) => {{
                    const rect = el.getBoundingClientRect();
                    const label = (el.getAttribute("aria-label") || "").toLowerCase();
                    const placeholder = (el.placeholder || "").toLowerCase();
                    return (
                        rect.width > 0 &&
                        rect.height > 0 &&
                        (
                            label.includes("your answer") ||
                            label.includes("wispr flow") ||
                            placeholder.includes("wispr flow")
                        )
                    );
                }});

                if (inputs.length > 0) {{
                    const target = inputs[0];
                    if (
                        target.dataset.miFocusedNonce !== nonce ||
                        doc.activeElement !== target
                    ) {{
                        target.dataset.miFocusedNonce = nonce;
                        try {{
                            target.focus({{ preventScroll: true }});
                        }} catch (e) {{
                            target.focus();
                        }}
                        const len = target.value.length;
                        try {{
                            target.setSelectionRange(len, len);
                        }} catch (e) {{}}
                    }}
                }}
            }}

            setTimeout(focusInterviewBox, {int(delay_ms)});
            setTimeout(focusInterviewBox, {int(delay_ms) + 250});
        }})();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


def _interview_auto_submit_timer(
    nonce: int,
    idle_seconds: int = 5,
    button_label: str = "Submit answer",
) -> None:
    """Watches the native Streamlit textarea and clicks Submit after idle_seconds."""
    safe_btn_label = json.dumps(button_label.lower())
    components.html(
        f"""
        <div style="
            display:flex;
            align-items:center;
            gap:10px;
            font-family:'Plus Jakarta Sans',system-ui,sans-serif;
            color:#475569;
            font-size:13px;
            padding:4px 2px;
        ">
            <span id="mi-timer-icon">🎙️</span>
            <span id="mi-timer-status">Cursor active — dictate with Wispr Flow (auto-submits after {int(idle_seconds)}s pause)</span>
            <span id="mi-timer-count" style="
                display:none;
                background:#ECFDF5;
                color:#047857;
                padding:3px 10px;
                border-radius:999px;
                font-weight:800;
            "></span>
        </div>

        <script>
        (function() {{
            const doc = window.parent.document;
            const nonce = "{nonce}";
            const idleSeconds = {int(idle_seconds)};
            const targetBtnText = {safe_btn_label};

            const status = document.getElementById("mi-timer-status");
            const count = document.getElementById("mi-timer-count");
            const icon = document.getElementById("mi-timer-icon");

            let timer = null;
            let countdown = null;
            let poll = null;
            let lastInputTime = 0;
            let lastValue = "";
            let submitted = false;

            function findAnswerTextarea() {{
                return Array.from(doc.querySelectorAll("textarea")).find((el) => {{
                    const rect = el.getBoundingClientRect();
                    const placeholder = (el.placeholder || "").toLowerCase();
                    return rect.width > 0 && rect.height > 0 && placeholder.includes("wispr flow");
                }});
            }}

            function findSubmitButton() {{
                return Array.from(doc.querySelectorAll("button")).find((btn) => {{
                    const rect = btn.getBoundingClientRect();
                    const text = (btn.innerText || btn.textContent || "").trim().toLowerCase();
                    return rect.width > 0 && rect.height > 0 && !btn.disabled && text.includes(targetBtnText);
                }});
            }}

            function resetTimers() {{
                clearTimeout(timer);
                clearInterval(countdown);
                timer = null;
                countdown = null;
            }}

            function submitAnswer() {{
                if (submitted) return;
                const textarea = findAnswerTextarea();
                if (!textarea || !textarea.value.trim()) {{
                    status.textContent = "Cursor active — dictate with Wispr Flow (auto-submits after " + idleSeconds + "s pause)";
                    icon.textContent = "🎙️";
                    count.style.display = "none";
                    return;
                }}

                submitted = true;
                resetTimers();
                clearInterval(poll);

                status.textContent = "Submitting your answer...";
                icon.textContent = "🚀";
                count.style.display = "none";

                textarea.dispatchEvent(new Event("change", {{ bubbles: true }}));
                textarea.blur();

                setTimeout(() => {{
                    const btn = findSubmitButton();
                    if (btn) {{
                        btn.click();
                    }}
                }}, 80);
            }}

            function updateCountdown() {{
                if (!lastInputTime || submitted) return;
                const elapsed = (Date.now() - lastInputTime) / 1000;
                const remaining = Math.max(0, idleSeconds - elapsed);
                count.textContent = Math.ceil(remaining) + "s";
                if (remaining <= 0) {{
                    submitAnswer();
                }}
            }}

            function onTextChanged(textarea) {{
                if (!textarea || submitted) return;
                const current = textarea.value;
                lastValue = current;

                if (!current.trim()) {{
                    resetTimers();
                    lastInputTime = 0;
                    status.textContent = "Cursor active — dictate with Wispr Flow (auto-submits after " + idleSeconds + "s pause)";
                    icon.textContent = "🎙️";
                    count.style.display = "none";
                    return;
                }}

                lastInputTime = Date.now();
                resetTimers();

                status.textContent = "Dictation detected — auto-submitting in:";
                icon.textContent = "⏳";
                count.style.display = "inline-block";
                count.textContent = idleSeconds + "s";

                countdown = setInterval(updateCountdown, 200);
                timer = setTimeout(submitAnswer, idleSeconds * 1000);
            }}

            function handleInput(event) {{
                const textarea = findAnswerTextarea();
                if (!textarea || event.target !== textarea) return;
                onTextChanged(textarea);
            }}

            if (doc.__miAutoSubmitHandler) {{
                doc.removeEventListener("input", doc.__miAutoSubmitHandler, true);
            }}
            doc.__miAutoSubmitHandler = handleInput;
            doc.addEventListener("input", handleInput, true);

            const initialBox = findAnswerTextarea();
            if (initialBox) {{
                lastValue = initialBox.value;
                if (lastValue.trim()) {{
                    onTextChanged(initialBox);
                }}
            }}

            poll = setInterval(() => {{
                if (submitted) {{
                    clearInterval(poll);
                    return;
                }}
                const textarea = findAnswerTextarea();
                if (textarea && textarea.value !== lastValue) {{
                    onTextChanged(textarea);
                }}
            }}, 250);
        }})();
        </script>
        """,
        height=44,
        scrolling=False,
    )


def apply_interview_layout():
    active_feature = st.session_state.get("active_feature", "Home")
    phase = st.session_state.get("interview_phase", "setup")

    is_live_interview = (
        active_feature == "Mock Interview"
        and phase in {"interviewer", "candidate", "processing", "feedback"}
    )

    if is_live_interview:
        st.markdown(
            """
            <style>
                [data-testid="stHeader"] {
                    height: 0 !important;
                    min-height: 0 !important;
                }

                [data-testid="stMainBlockContainer"] {
                    max-width: 100% !important;
                    min-height: 100vh !important;
                    padding-top: 0.5rem !important;
                    padding-bottom: 0 !important;
                    margin-bottom: 0 !important;
                }

                [data-testid="stMain"] {
                    padding-bottom: 0 !important;
                    margin-bottom: 0 !important;
                }

                [data-testid="stVerticalBlock"] {
                    gap: 0.5rem !important;
                }

                [data-testid="stMainBlockContainer"] > div {
                    padding-bottom: 0 !important;
                }

                h1, h2, h3 {
                    margin-top: 0.2rem !important;
                    margin-bottom: 0.3rem !important;
                }

                p {
                    margin-bottom: 0.3rem !important;
                }

                .stButton {
                    margin-bottom: 0 !important;
                }

                [data-testid="stForm"] {
                    padding: 0.5rem !important;
                }

                footer {
                    display: none !important;
                }
            </style>
            """,
            unsafe_allow_html=True,
        )
        if phase == "interviewer":
            st.markdown(
                """
                <style>
                    .split-card {
                        min-height: calc(100vh - 240px) !important;
                        height: calc(100vh - 240px) !important;
                    }

                    [data-testid="stMainBlockContainer"] {
                        min-height: 100vh !important;
                    }
                </style>
                """,
                unsafe_allow_html=True,
            )


# -----------------------------------------------------------------------------
# STYLES
# -----------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
    }

    .stApp {
        background: linear-gradient(135deg, #F1F5F9 0%, #EAF1FB 55%, #F0FDFA 100%);
        color: #0F172A;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0B1220 0%, #172554 100%);
        border-right: 1px solid rgba(255,255,255,0.08);
    }

    [data-testid="stSidebar"] * {
        color: #E2E8F0 !important;
    }

    [data-testid="stSidebar"] input,
    [data-testid="stSidebar"] select,
    [data-testid="stSidebar"] [data-baseweb="select"] * {
        color: #0F172A !important;
    }

    [data-testid="stSidebar"] .stCaption {
        color: #94A3B8 !important;
    }

    [data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
        background: #1E293B !important;
        color: #E2E8F0 !important;
        border: 1px solid #475569 !important;
    }

    [data-testid="stSidebar"] div.stButton > button[kind="secondary"]:disabled {
        background: #243247 !important;
        color: #CBD5E1 !important;
        border-color: #475569 !important;
        opacity: 1 !important;
    }

    [data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover:not(:disabled) {
        background: #334155 !important;
        color: #FFFFFF !important;
    }

    .studio-topbar {
        background: linear-gradient(120deg, #0B1220 0%, #172554 65%, #1E40AF 100%);
        color: #FFFFFF;
        border-radius: 16px;
        padding: 1rem 1.3rem;
        margin-bottom: 0.8rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.6rem;
        box-shadow: 0 8px 24px -10px rgba(15,23,42,0.35);
    }

    .split-card {
        background: #FFFFFF;
        border: 1.5px solid #DCE5F0;
        border-radius: 18px;
        padding: 1rem;
        min-height: 220px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        box-shadow: 0 6px 20px -10px rgba(15,23,42,0.12);
        transition: all 0.2s ease;
    }

    .split-card-active-ai {
        border-color: #2563EB;
        box-shadow: 0 0 0 3px rgba(37,99,235,0.12),
                    0 10px 24px -12px rgba(37,99,235,0.3);
    }

    .split-card-active-user {
        border-color: #0D9488;
        box-shadow: 0 0 0 3px rgba(13,148,136,0.12),
                    0 10px 24px -12px rgba(13,148,136,0.3);
    }

    .split-card-processing {
        border-color: #D97706;
        box-shadow: 0 0 0 3px rgba(217,119,6,0.12);
    }

    .peer-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 0.7rem;
        gap: 0.5rem;
    }

    .peer-identity {
        display: flex;
        align-items: center;
        gap: 0.7rem;
    }

    .peer-avatar {
        width: 42px;
        height: 42px;
        border-radius: 13px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.2rem;
        color: #FFFFFF;
        flex-shrink: 0;
    }

    .avatar-ai {
        background: linear-gradient(135deg, #2563EB, #1D4ED8);
    }

    .avatar-user {
        background: linear-gradient(135deg, #0D9488, #0F766E);
    }

    .wave-box {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        height: 26px;
        padding: 0 6px;
    }

    .wave-bar {
        width: 4px;
        height: 8px;
        border-radius: 999px;
        background: #94A3B8;
        opacity: 0.45;
    }

    .wave-active-ai .wave-bar {
        background: #2563EB;
        opacity: 1;
        animation: eqBounce 0.9s infinite ease-in-out;
    }

    .wave-active-user .wave-bar {
        background: #0D9488;
        opacity: 1;
        animation: eqBounce 0.8s infinite ease-in-out;
    }

    .wave-bar:nth-child(2) { animation-delay: 0.15s; }
    .wave-bar:nth-child(3) { animation-delay: 0.30s; }
    .wave-bar:nth-child(4) { animation-delay: 0.45s; }
    .wave-bar:nth-child(5) { animation-delay: 0.60s; }

    @keyframes eqBounce {
        0%, 100% { height: 6px; }
        50% { height: 24px; }
    }

    .question-bubble {
        background: #EFF6FF;
        border-left: 4px solid #2563EB;
        border-radius: 0 12px 12px 0;
        padding: 0.8rem 1rem;
        font-size: 0.96rem;
        font-weight: 600;
        line-height: 1.45;
        color: #172554;
        margin: 0.4rem 0 0.7rem 0;
    }

    .processing-banner {
        background: linear-gradient(110deg, #FFFBEB 0%, #FEF3C7 100%);
        border: 1px solid #F59E0B;
        border-radius: 13px;
        padding: 0.8rem 1rem;
        margin: 0.5rem 0 0.7rem 0;
        color: #78350F;
    }

    .info-banner {
        background: #EFF6FF;
        border: 1px solid #BFDBFE;
        border-radius: 12px;
        padding: 0.7rem 0.9rem;
        color: #1E40AF;
        margin: 0.4rem 0 0.7rem 0;
    }

    .mi-card {
        background: #FFFFFF;
        border: 1px solid #DCE5F0;
        border-radius: 14px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.7rem;
    }

    .stTextArea textarea, .stTextInput input {
        background: #FFFFFF !important;
        color: #0F172A !important;
        border: 1.5px solid #2563EB !important;
        border-radius: 11px !important;
        font-size: 0.95rem !important;
        line-height: 1.5 !important;
    }

    .stTextArea textarea:focus, .stTextInput input:focus {
        border-color: #059669 !important;
        box-shadow: 0 0 0 3px rgba(5,150,105,0.16) !important;
    }

    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] label {
        color: #0F172A !important;
    }

    div.stButton > button,
    div.stFormSubmitButton > button {
        border-radius: 10px;
        font-weight: 700;
        border: none;
        transition: all 0.2s ease;
    }

    div.stButton > button[kind="secondary"],
    div.stFormSubmitButton > button[kind="secondary"] {
        background: #FFFFFF;
        color: #0F172A;
        border: 1px solid #CBD5E1;
    }

    div.stButton > button[kind="primary"],
    div.stFormSubmitButton > button[kind="primary"] {
        background: linear-gradient(120deg, #2563EB, #1D4ED8);
        color: #FFFFFF;
    }

    div.stButton > button[kind="primary"]:hover {
        background: linear-gradient(120deg, #1D4ED8, #1E40AF);
        box-shadow: 0 4px 12px rgba(37,99,235,0.25);
    }

    h1, h2, h3 {
        color: #0F172A;
    }

    [data-testid="stCaptionContainer"] {
        color: #475569 !important;
    }

    @media (max-height: 850px) {
        .split-card {
            min-height: 190px;
            padding: 0.8rem;
        }
        .question-bubble {
            font-size: 0.88rem;
            padding: 0.65rem 0.8rem;
        }
        .peer-avatar {
            width: 36px;
            height: 36px;
            font-size: 1rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# -----------------------------------------------------------------------------
# SESSION STATE
# active_feature: Home | Mock Interview | Interview History | Topic Learning
# interview_phase: setup | interviewer | candidate | processing | feedback | completed
# -----------------------------------------------------------------------------
defaults = {
    "active_feature": "Home",
    "session_id": f"int_{uuid.uuid4().hex[:10]}",
    "role": "",
    "level": "Beginner",
    "years_experience": 0,
    "manual_experience_unit": "Years",
    "skills": [],
    "language": "English",
    "question_num": 1,
    "main_questions_asked": 0,
    "max_questions": 5,
    "followup_count": 0,
    "max_followups": 1,
    "is_followup_turn": False,
    "current_question": "",
    "active_audio": None,
    "active_audio_mime": "audio/wav",
    "audio_playing": False,
    "feedback": "",
    "overall_summary": "",
    "interview_ended": False,
    "interview_phase": "setup",
    "interview_audio_purpose": "",
    "processing_stage": "",
    "chat_log": [],
    "transcript": [],
    "force_eval_next": False,
    "pending_answer": "",
    "pending_answer_event_logged": False,
    "turn_nonce": 0,
    "last_error": "",
    "show_extra_panels": False,
    "tl_nonce": 0,
    "setup_mode": "choose",
    "voice_setup_active": False,
    "voice_setup_step": "",
    "voice_setup_phase": "",
    "voice_setup_prompt": "",
    "voice_setup_token": "",
    "voice_setup_clarification_count": 0,
    "tl_scroll_to_top": False,
    "selected_history_id": "",
    "tts_voice": None,
    "tts_voice_language": "",
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

st.session_state["_supported_languages"] = list(settings.SUPPORTED_LANGUAGES)
apply_interview_layout()


def _safe_index(options, selected):
    try:
        return list(options).index(selected)
    except (ValueError, TypeError):
        return 0


def _wave_html(active_class=""):
    class_name = f"wave-box {active_class}".strip()
    bars = "".join('<span class="wave-bar"></span>' for _ in range(5))
    return f'<div class="{class_name}">{bars}</div>'


def _record_event(event_type: str, speaker: str, content: str) -> None:
    repository = InterviewRepository()
    try:
        repository.add_event(
            session_id=st.session_state.session_id,
            event_type=event_type,
            speaker=speaker,
            content=content,
        )
    finally:
        repository.close()


def _profile_from_state() -> InterviewProfile:
    return InterviewProfile(
        role=st.session_state.role,
        years_experience=st.session_state.years_experience,
        difficulty=st.session_state.level,
        max_questions=st.session_state.max_questions,
        skills=st.session_state.skills,
        language=st.session_state.language,
    )


def _profile_summary(profile: InterviewProfile) -> str:
    return (
        f"Role: {profile.role}. Experience: {format_experience(profile.years_experience)}. "
        f"Difficulty: {profile.difficulty}. Questions: {profile.max_questions}. "
        f"Skills: {', '.join(profile.skills)}. Language: {profile.language}."
    )


def _save_profile(
    profile: InterviewProfile,
    status: str,
    overall_summary: str | None = None,
) -> None:
    st.session_state.role = profile.role
    st.session_state.years_experience = profile.years_experience
    st.session_state.level = profile.difficulty
    st.session_state.max_questions = profile.max_questions
    st.session_state.skills = profile.skills
    st.session_state.language = profile.language
    available_voices = VOICE_OPTIONS_BY_LANGUAGE.get(
        profile.language,
        VOICE_OPTIONS_BY_LANGUAGE["English"],
    )
    if (
        st.session_state.tts_voice_language != profile.language
        or st.session_state.tts_voice not in available_voices.values()
    ):
        st.session_state.tts_voice_language = ""

    repository = InterviewRepository()
    try:
        repository.create_or_update_session(
            session_id=st.session_state.session_id,
            role=profile.role,
            level=profile.difficulty,
            language=profile.language,
            years_experience=profile.years_experience,
            skills=profile.skills,
            max_questions=profile.max_questions,
            status=status,
            overall_summary=overall_summary,
        )
    finally:
        repository.close()


def _persist_partial_voice_profile() -> None:
    repository = InterviewRepository()
    try:
        repository.create_or_update_session(
            session_id=st.session_state.session_id,
            role=st.session_state.role or "Voice setup in progress",
            level=st.session_state.level,
            language=st.session_state.language,
            years_experience=st.session_state.years_experience,
            skills=st.session_state.skills,
            max_questions=st.session_state.max_questions,
            status="setup",
        )
    finally:
        repository.close()


def _format_timestamp(value) -> str:
    return format_ist_timestamp(value)


VOICE_SETUP_STEPS = (
    "role",
    "years_experience",
    "difficulty",
    "max_questions",
    "skills",
    "language",
)


def _role_skill_prompt(role: str) -> str:
    known_question = build_known_role_skill_question(role)
    if known_question:
        return known_question

    fallback = build_role_skill_question_fallback(role)
    prompt = build_role_skill_question_prompt(role)
    try:
        response = get_llm(temperature=0).invoke([HumanMessage(content=prompt)])
        suggestion = " ".join(str(response.content).split())
        if suggestion == "UNCERTAIN":
            _record_event(
                "onboarding_prompt_fallback",
                "system",
                "The role did not have confidently identifiable skill examples; an open-ended prompt was used.",
            )
            return fallback
        if suggestion.startswith("CONFIDENT: "):
            question = suggestion.removeprefix("CONFIDENT: ").strip()
            if 20 <= len(question) <= 260 and "?" in question:
                return question
        _record_event(
            "onboarding_prompt_fallback",
            "system",
            "The skill prompt did not meet the relevance contract; an open-ended prompt was used.",
        )
        st.session_state.last_error = (
            "I couldn't confidently suggest topics for this role just now. "
            "You can name any areas you'd like to practice."
        )
    except Exception:
        _record_event(
            "onboarding_prompt_fallback",
            "system",
            "Role-specific skill examples could not be generated; a general role-aware prompt was used.",
        )
        st.session_state.last_error = (
            "I couldn't generate role-specific examples just now. "
            "You can name any areas you'd like to practice."
        )
    return fallback


def _classify_voice_answer(prompt: str, purpose: str) -> str:
    try:
        response = get_llm(temperature=0).invoke([HumanMessage(content=prompt)])
    except Exception as exc:
        raise ValueError(
            f"The {purpose} interpreter is unavailable right now. "
            "Please try describing your preference another way."
        ) from exc
    return " ".join(str(response.content).split())


def _voice_setup_prompt_for(field: str) -> str:
    role = st.session_state.role.strip() or "target"
    if field == "skills":
        return _role_skill_prompt(role)
    return build_voice_setup_question(field, role)


def _queue_voice_prompt(text: str, event_type: str = "voice_setup_prompt") -> None:
    st.session_state.voice_setup_prompt = text
    st.session_state.voice_setup_phase = "speaking"
    st.session_state.turn_nonce += 1
    _record_event(event_type, "interviewer", text)

    try:
        audio_bytes, mime_type = synthesize_speech(
            text,
            st.session_state.language or "English",
            voice=_voice_for_language(st.session_state.language or "English"),
        )
    except Exception as exc:
        st.session_state.active_audio = None
        st.session_state.audio_playing = False
        st.session_state.voice_setup_phase = "speaking"
        st.session_state.last_error = f"Voice playback unavailable; trying browser speech: {exc}"
        _record_event("system_error", "system", st.session_state.last_error)
        return

    st.session_state.active_audio = audio_bytes
    st.session_state.active_audio_mime = mime_type or "audio/mpeg"
    st.session_state.audio_playing = True
    if not audio_bytes:
        st.session_state.active_audio = None
        st.session_state.audio_playing = False
        st.session_state.voice_setup_phase = "speaking"
        st.session_state.last_error = "The speech service returned no audio; trying browser speech."


def _start_voice_setup() -> None:
    if st.session_state.language != "English":
        st.session_state.tts_voice_language = ""
    st.session_state.active_feature = "Mock Interview"
    st.session_state.setup_mode = "voice"
    st.session_state.voice_setup_active = True
    st.session_state.voice_setup_step = VOICE_SETUP_STEPS[0]
    st.session_state.voice_setup_token = ""
    st.session_state.voice_setup_clarification_count = 0
    st.session_state.session_id = f"int_{uuid.uuid4().hex}"
    st.session_state.role = ""
    st.session_state.years_experience = 0
    st.session_state.level = "Beginner"
    st.session_state.max_questions = 5
    st.session_state.skills = []
    st.session_state.language = "English"
    st.session_state.transcript = []
    st.session_state.chat_log = []

    repository = InterviewRepository()
    try:
        repository.create_or_update_session(
            session_id=st.session_state.session_id,
            role="Voice setup in progress",
            level="Beginner",
            language="English",
            years_experience=0,
            skills=[],
            max_questions=5,
            status="setup",
        )
    finally:
        repository.close()

    _queue_voice_prompt(_voice_setup_prompt_for("role"))
    st.rerun()


def _parse_setup_value(field: str, answer: str):
    value = answer.strip()
    if field == "role":
        if not 2 <= len(value) <= 120:
            raise ValueError("Please say a role between 2 and 120 characters.")
        return " ".join(value.split())
    if field == "years_experience":
        return parse_experience_years(value)
    if field == "difficulty":
        return parse_difficulty_with_classifier(
            value,
            lambda prompt: _classify_voice_answer(prompt, "difficulty"),
        )
    if field == "max_questions":
        return parse_spoken_number(value, 1, 10)
    if field == "skills":
        if value.lower() in {
            "skip",
            "none",
            "no",
            "no skills",
            "no preference",
            "no particular skills",
            "any",
        }:
            return []
        profile = InterviewProfile(
            role="Example role",
            years_experience=0,
            difficulty="Beginner",
            max_questions=5,
            skills=value,
        )
        return profile.skills
    if field == "language":
        return parse_language(value)
    raise ValueError("That setup field is not supported.")


def _apply_voice_correction(answer: str) -> bool:
    correction = parse_profile_correction(answer)
    if not correction:
        return False

    field, new_value = correction
    profile = _profile_from_state().model_dump()
    if field == "role":
        profile["role"] = _parse_setup_value("role", new_value)
    elif field == "years_experience":
        profile["years_experience"] = _parse_setup_value(
            "years_experience", new_value
        )
    elif field == "difficulty":
        profile["difficulty"] = _parse_setup_value("difficulty", new_value)
    elif field == "max_questions":
        profile["max_questions"] = _parse_setup_value("max_questions", new_value)
    elif field == "skills":
        profile["skills"] = _parse_setup_value("skills", new_value)
    elif field == "language":
        profile["language"] = _parse_setup_value("language", new_value)

    validated = InterviewProfile.model_validate(profile)
    _save_profile(validated, status="setup")
    return True


def _handle_voice_setup_answer(answer: str, token: str) -> None:
    if not answer or not token or token == st.session_state.voice_setup_token:
        return
    st.session_state.voice_setup_token = token
    _record_event("voice_setup_response", "candidate", answer)

    step = st.session_state.voice_setup_step
    if step in VOICE_SETUP_STEPS:
        try:
            field_value = _parse_setup_value(step, answer)
            st.session_state[step if step != "difficulty" else "level"] = field_value
            if step == "skills":
                st.session_state.skills = field_value
            _persist_partial_voice_profile()
            next_index = VOICE_SETUP_STEPS.index(step) + 1
            if next_index < len(VOICE_SETUP_STEPS):
                next_step = VOICE_SETUP_STEPS[next_index]
                st.session_state.voice_setup_step = next_step
                _queue_voice_prompt(_voice_setup_prompt_for(next_step))
                return

            profile = _profile_from_state()
            _save_profile(profile, status="setup")
            st.session_state.voice_setup_step = "profile_confirmation"
            _queue_voice_prompt(
                f"Here's the interview profile I have: {_profile_summary(profile)} "
                "Is everything right, or would you like to change anything?",
                event_type="profile_confirmation_prompt",
            )
            return
        except (ValidationError, ValueError) as exc:
            message = str(exc).splitlines()[0]
            _queue_voice_prompt(
                f"I didn't quite catch that. {message} "
                f"{st.session_state.voice_setup_prompt}",
                event_type="voice_setup_reprompt",
            )
            return

    if step in {"profile_confirmation", "profile_correction"}:
        try:
            if _apply_voice_correction(answer):
                profile = _profile_from_state()
                st.session_state.voice_setup_step = "profile_confirmation"
                _queue_voice_prompt(
                    f"Thanks, I've updated that. {_profile_summary(profile)} "
                    "Does everything look right now?",
                    event_type="profile_confirmation_prompt",
                )
                return
        except (ValidationError, ValueError) as exc:
            message = str(exc).splitlines()[0]
            _queue_voice_prompt(
                f"I couldn't make that update yet. {message} "
                "Could you tell me what you'd like to change in your own words?",
                event_type="voice_setup_reprompt",
            )
            st.session_state.voice_setup_step = "profile_correction"
            return

        if is_profile_confirmation(answer):
            st.session_state.voice_setup_step = "ready_confirmation"
            _queue_voice_prompt(
                "Are you ready to begin your mock interview?",
                event_type="readiness_prompt",
            )
            return
        if is_negative_confirmation(answer) or step == "profile_correction":
            st.session_state.voice_setup_step = "profile_correction"
            _queue_voice_prompt(
                "Of course. What would you like to adjust? You can describe "
                "the change naturally, for example, “I have six months of experience.”",
                event_type="voice_setup_reprompt",
            )
            return

        st.session_state.voice_setup_step = "profile_correction"
        _queue_voice_prompt(
            "I didn't quite catch that. Does the profile look right, or is "
            "there anything you'd like to change?",
            event_type="voice_setup_reprompt",
        )
        return

    if step == "ready_confirmation":
        try:
            if _apply_voice_correction(answer):
                profile = _profile_from_state()
                st.session_state.voice_setup_step = "profile_confirmation"
                _queue_voice_prompt(
                    f"Thanks, I've updated that. {_profile_summary(profile)} "
                    "Does everything look right now?",
                    event_type="profile_confirmation_prompt",
                )
                return
        except (ValidationError, ValueError) as exc:
            message = str(exc).splitlines()[0]
            _queue_voice_prompt(
                f"I couldn't make that update yet. {message} "
                "Could you describe the change another way?",
                event_type="voice_setup_reprompt",
            )
            st.session_state.voice_setup_step = "profile_correction"
            return

        try:
            readiness = classify_readiness_intent(
                answer,
                lambda prompt: _classify_voice_answer(prompt, "readiness"),
            )
        except ValueError as exc:
            _record_event("readiness_interpreter_fallback", "system", str(exc))
            readiness = "unclear"

        if readiness == "ready":
            profile = _profile_from_state()
            session_id = st.session_state.session_id
            begin_session(
                profile,
                session_id=session_id,
                preserve_setup_events=True,
            )
            return
        if readiness == "not_ready":
            st.session_state.voice_setup_step = "profile_correction"
            _queue_voice_prompt(
                "No problem. What would you like to change?",
                event_type="voice_setup_reprompt",
            )
            return
        clarification, should_pause = build_readiness_fallback(
            st.session_state.voice_setup_clarification_count
        )
        if should_pause:
            st.session_state.voice_setup_step = "setup_paused"
            event_type = "voice_setup_paused"
        else:
            st.session_state.voice_setup_clarification_count += 1
            event_type = "readiness_clarification"
        _queue_voice_prompt(clarification, event_type=event_type)


def _set_phase(phase, processing_stage=""):
    st.session_state.interview_phase = phase
    st.session_state.processing_stage = processing_stage


def _browser_voice_language() -> str:
    return {
        "English": "en-US",
        "Hindi": "hi-IN",
        "Hinglish": "hi-IN",
    }.get(st.session_state.language, "en-US")


def _voice_for_language(language: str) -> str:
    options = VOICE_OPTIONS_BY_LANGUAGE.get(
        language,
        VOICE_OPTIONS_BY_LANGUAGE["English"],
    )
    selected_voice = st.session_state.tts_voice
    if (
        st.session_state.tts_voice_language == language
        and selected_voice in options.values()
    ):
        return selected_voice
    return default_voice_for_language(language)


def _play_interviewer_text(text: str, purpose: str) -> None:
    st.session_state.current_question = text
    st.session_state.interview_audio_purpose = purpose
    st.session_state.active_audio = None
    st.session_state.audio_playing = True
    st.session_state.turn_nonce += 1
    _set_phase("interviewer")

    try:
        audio_bytes, mime_type = synthesize_speech(
            text,
            st.session_state.language,
            voice=_voice_for_language(st.session_state.language),
        )
        if not audio_bytes:
            raise ValueError("The TTS engine returned empty audio.")
        st.session_state.active_audio = audio_bytes
        st.session_state.active_audio_mime = mime_type or "audio/wav"
    except Exception as exc:
        st.session_state.last_error = (
            f"Text-to-speech unavailable; trying browser speech: {exc}"
        )
        _record_event("system_error", "system", st.session_state.last_error)


def _start_interview_intro(profile: InterviewProfile) -> None:
    intro = build_interview_intro(profile)
    _record_event("interview_intro", "interviewer", intro)
    st.session_state.chat_log.append(
        {"role": "interviewer", "text": intro, "meta": "Interview introduction"}
    )
    _play_interviewer_text(intro, "introduction")


def _handle_interview_start_failure(exc: Exception) -> None:
    st.session_state.last_error = f"Could not start the interview: {exc}"
    _record_event("system_error", "system", st.session_state.last_error)
    _save_profile(_profile_from_state(), status="failed")
    _set_phase("setup")
    st.session_state.setup_mode = "manual"


def repeat_current_question(requested_via: str = "button") -> None:
    question = st.session_state.current_question.strip()
    if not question:
        return
    if requested_via == "button":
        _record_event(
            "repeat_request",
            "candidate",
            "Requested a repeat using the Repeat question button.",
        )
        st.session_state.chat_log.append(
            {"role": "candidate", "text": "Repeat question requested.", "meta": "Repeat"}
        )
    _record_event("question_repeated", "interviewer", question)
    st.session_state.chat_log.append(
        {"role": "interviewer", "text": question, "meta": "Repeated question"}
    )
    _play_interviewer_text(question, "repeat")


def _navigate_to(page_name: str):
    st.session_state.active_feature = page_name
    if page_name == "Topic Learning":
        st.session_state.tl_nonce = st.session_state.get("tl_nonce", 0) + 1
        st.session_state.tl_scroll_to_top = True
    st.rerun()


def render_sidebar_navigation():
    current = st.session_state.active_feature
    active_interview = (
        current == "Mock Interview"
        and st.session_state.interview_phase
        in {"interviewer", "candidate", "processing", "feedback"}
    ) or st.session_state.voice_setup_active
    nav_items = [
        ("Home", "⌂  Home"),
        ("Topic Learning", "▤  Topic Learning"),
        ("Mock Interview", "◉  Mock Interview"),
        ("Career Story Coach", "🚀  Career Story Coach"),
        ("Interview History", "▣  History"),
    ]

    with st.sidebar:
        st.markdown(
            """
            <div style="padding:0.6rem 0.3rem 1rem;">
                <div style="font-size:1.35rem;font-weight:800;color:#FFFFFF;">
                    🎙️ VoiceLearn AI
                </div>
                <div style="font-size:0.8rem;color:#CBD5E1;margin-top:0.25rem;">
                    Your voice-first learning workspace
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption("WORKSPACE")
        for page, label in nav_items:
            if st.button(
                label,
                key=f"sidebar_nav_{page}",
                width="stretch",
                type="primary" if current == page else "secondary",
                disabled=active_interview and page != current,
            ):
                _navigate_to(page)

        if active_interview:
            st.caption("Finish the current voice session before switching pages.")

        st.divider()
        language = (
            st.session_state.get("tl_language", st.session_state.language)
            if current == "Topic Learning"
            else st.session_state.language
        ) or "English"
        voice_options = VOICE_OPTIONS_BY_LANGUAGE.get(
            language,
            VOICE_OPTIONS_BY_LANGUAGE["English"],
        )
        voice_ids = list(voice_options.values())
        if (
            st.session_state.tts_voice_language != language
            or st.session_state.tts_voice not in voice_ids
        ):
            st.session_state.tts_voice = default_voice_for_language(language)
            st.session_state.tts_voice_language = language
        voice_labels = {voice_id: label for label, voice_id in voice_options.items()}
        st.selectbox(
            "Interviewer voice",
            options=voice_ids,
            format_func=lambda voice_id: voice_labels[voice_id],
            key="tts_voice",
            disabled=active_interview,
        )
        st.caption("Uses your selected Edge voice; local/browser fallbacks use their available voice.")


def _graph_input(action, question_num=None, user_answer=""):
    return {
        "session_id": st.session_state.session_id,
        "role": st.session_state.role,
        "level": st.session_state.level,
        "years_experience": st.session_state.years_experience,
        "skills": st.session_state.skills,
        "language": st.session_state.language,
        "question_num": question_num or st.session_state.question_num,
        "max_questions": st.session_state.max_questions,
        "followup_count": st.session_state.followup_count,
        "max_followups": st.session_state.max_followups,
        "current_question": st.session_state.current_question,
        "question_category": st.session_state.get("question_category", ""),
        "user_answer": user_answer,
        "action": action,
        "transcript": st.session_state.transcript,
        "score": 0,
        "feedback": "",
        "overall_summary": "",
    }


# -----------------------------------------------------------------------------
# INTERVIEW ACTIONS
# -----------------------------------------------------------------------------
def ask_new_question(q_num: int):
    st.session_state.question_num = q_num
    st.session_state.followup_count = 0
    st.session_state.is_followup_turn = False
    st.session_state.feedback = ""
    st.session_state.turn_nonce += 1
    st.session_state.interview_audio_purpose = "question"
    st.session_state.current_question = ""
    st.session_state.active_audio = None
    _set_phase("processing", "Preparing your next interview question...")

    result = interview_graph.invoke(_graph_input("ask_question", question_num=q_num))
    question_text = str(result.get("current_question", "")).strip()
    if not question_text:
        raise ValueError("The interviewer did not return a question.")

    st.session_state.question_num = q_num
    st.session_state.main_questions_asked = q_num
    st.session_state.current_question = question_text
    st.session_state.question_category = result.get("question_category", "")
    _record_event(
        "interview_question",
        "interviewer",
        question_text,
    )
    st.session_state.chat_log.append(
        {
            "role": "interviewer",
            "text": question_text,
            "meta": f"Question {q_num} of {st.session_state.max_questions}",
        }
    )

    _play_interviewer_text(question_text, "question")


def begin_session(
    profile: InterviewProfile,
    session_id: str | None = None,
    preserve_setup_events: bool = False,
):
    st.session_state.active_feature = "Mock Interview"
    st.session_state.session_id = session_id or f"int_{uuid.uuid4().hex}"
    _save_profile(profile, status="active")
    if not preserve_setup_events:
        _record_event(
            "profile_configured",
            "candidate",
            _profile_summary(profile),
        )
    st.session_state.question_num = 1
    st.session_state.main_questions_asked = 0
    st.session_state.followup_count = 0
    st.session_state.is_followup_turn = False
    st.session_state.feedback = ""
    st.session_state.overall_summary = ""
    st.session_state.interview_ended = False
    st.session_state.interview_phase = "processing"
    st.session_state.interview_audio_purpose = ""
    st.session_state.processing_stage = "Starting your interview..."
    st.session_state.chat_log = []
    st.session_state.transcript = []
    st.session_state.force_eval_next = False
    st.session_state.last_error = ""
    st.session_state.pending_answer = ""
    st.session_state.pending_answer_event_logged = False
    st.session_state.voice_setup_active = False
    st.session_state.voice_setup_step = ""
    st.session_state.voice_setup_phase = ""
    st.session_state.active_audio = None
    st.session_state.audio_playing = False

    try:
        _start_interview_intro(profile)
    except Exception as exc:
        _handle_interview_start_failure(exc)
    st.rerun()


def generate_final_report():
    _set_phase("processing", "Preparing your final interview scorecard...")
    try:
        result = interview_graph.invoke(
            {
                "session_id": st.session_state.session_id,
                "role": st.session_state.role,
                "level": st.session_state.level,
                "years_experience": st.session_state.years_experience,
                "skills": st.session_state.skills,
                "language": st.session_state.language,
                "question_num": st.session_state.main_questions_asked,
                "max_questions": st.session_state.max_questions,
                "followup_count": 0,
                "max_followups": st.session_state.max_followups,
                "current_question": "",
                "question_category": "",
                "user_answer": "",
                "action": "summarize",
                "transcript": st.session_state.transcript,
                "score": 0,
                "feedback": "",
                "overall_summary": "",
            }
        )
        summary = result.get("overall_summary", "")
        if not summary:
            raise ValueError("The LLM returned an empty final scorecard.")
    except Exception as exc:
        summary = (
            "### Overall readiness\n\n"
            "The AI summary could not be generated. Review your individual "
            "scores and feedback below.\n\n"
            "### Feedback across your answers\n\n"
            "Review the per-question feedback for patterns and recurring areas "
            "to practice.\n\n"
            "### 2. Top 2 Strengths\n\n"
            "Unavailable because final summary generation failed.\n\n"
            "### 3. Top 2 Areas of Improvement\n\n"
            "Unavailable because final summary generation failed.\n\n"
            "### 4. Recommendations for Improvement\n\n"
            "Review the per-answer feedback for next steps."
        )
        st.session_state.last_error = (
            f"The interview is complete, but the final summary failed: {exc}"
        )
        _record_event("system_error", "system", st.session_state.last_error)
    st.session_state.overall_summary = summary
    _record_event(
        "final_summary",
        "interviewer",
        st.session_state.overall_summary,
    )
    _save_profile(
        _profile_from_state(),
        status="completed",
        overall_summary=summary,
    )
    st.session_state.interview_ended = True
    st.session_state.active_audio = None
    st.session_state.audio_playing = False
    _set_phase("completed")


def process_answer(spoken_answer: str, force_eval: bool = False):
    spoken_answer = spoken_answer.strip()
    if not spoken_answer:
        st.warning("Please dictate or type an answer before submitting.")
        return

    if is_repeat_question_request(spoken_answer):
        st.session_state.chat_log.append(
            {"role": "candidate", "text": spoken_answer, "meta": "Repeat request"}
        )
        _record_event("repeat_request", "candidate", spoken_answer)
        repeat_current_question(requested_via="voice")
        return

    is_retry = (
        st.session_state.pending_answer_event_logged
        and st.session_state.pending_answer == spoken_answer
    )
    st.session_state.chat_log.append(
        {"role": "candidate", "text": spoken_answer, "meta": "Your answer"}
    )
    if not is_retry:
        _record_event("candidate_answer", "candidate", spoken_answer)
    st.session_state.pending_answer_event_logged = True
    st.session_state.pending_answer = ""
    _set_phase("processing", "Sending your answer to the AI interviewer...")

    try:
        with st.status(
            "AI interviewer is reviewing your answer...",
            expanded=True,
        ) as status:
            status.write("Your answer has been received.")
            status.write("Evaluating the response against the interview question.")
            result = interview_graph.invoke(
                _graph_input(
                    "evaluate" if force_eval else "",
                    user_answer=spoken_answer,
                )
            )
            status.write("Preparing the interviewer's next turn.")
            status.update(
                label="Response processed",
                state="complete",
                expanded=False,
            )

        action_taken = result.get("action", "evaluate")
        st.session_state.followup_count = result.get(
            "followup_count", st.session_state.followup_count
        )

        st.session_state.transcript.append(
            {
                "question_num": st.session_state.question_num,
                "question": st.session_state.current_question,
                "question_category": st.session_state.get("question_category", ""),
                "user_answer": spoken_answer,
                "action": action_taken,
                "score": result.get("score") if action_taken == "evaluate" else None,
                "feedback": result.get("feedback", ""),
            }
        )

        if action_taken == "followup":
            followup_question = str(result.get("current_question", "")).strip()
            if not followup_question:
                raise ValueError("The interviewer returned an empty follow-up question.")

            st.session_state.current_question = followup_question
            _record_event("followup_question", "interviewer", followup_question)
            st.session_state.is_followup_turn = True
            st.session_state.feedback = ""
            st.session_state.turn_nonce += 1
            st.session_state.chat_log.append(
                {
                    "role": "interviewer",
                    "text": followup_question,
                    "meta": f"Follow-up on Question {st.session_state.question_num}",
                }
            )
            _play_interviewer_text(followup_question, "followup")

        else:
            feedback = result.get("feedback", "")
            st.session_state.feedback = feedback
            _record_event("evaluation_feedback", "interviewer", feedback)
            st.session_state.followup_count = 0
            st.session_state.is_followup_turn = False
            st.session_state.chat_log.append(
                {
                    "role": "interviewer",
                    "text": feedback,
                    "meta": (
                        f"Evaluation • Question {st.session_state.question_num} "
                        f"of {st.session_state.max_questions}"
                    ),
                }
            )

            st.session_state.active_audio = None
            st.session_state.audio_playing = False
            st.session_state.pending_answer_event_logged = False

            if st.session_state.main_questions_asked >= st.session_state.max_questions:
                generate_final_report()
                return

            next_question_num = st.session_state.main_questions_asked + 1
            try:
                ask_new_question(next_question_num)
            except Exception as exc:
                st.session_state.last_error = (
                    "Your answer was evaluated, but the next question "
                    f"could not be generated: {exc}"
                )
                _record_event(
                    "system_error",
                    "system",
                    st.session_state.last_error,
                )
                generate_final_report()
            return

    except Exception as exc:
        st.session_state.last_error = f"We couldn't process that answer: {exc}"
        st.session_state.pending_answer = spoken_answer
        st.session_state.turn_nonce += 1
        _record_event("system_error", "system", st.session_state.last_error)
        _set_phase("candidate")
        st.error(st.session_state.last_error)


def reset_to_settings():
    st.session_state.current_question = ""
    st.session_state.active_audio = None
    st.session_state.audio_playing = False
    st.session_state.feedback = ""
    st.session_state.interview_ended = False
    st.session_state.interview_phase = "setup"
    st.session_state.transcript = []
    st.session_state.chat_log = []
    st.session_state.setup_mode = "choose"
    st.session_state.voice_setup_active = False
    st.session_state.voice_setup_step = ""
    st.session_state.voice_setup_phase = ""
    st.session_state.pending_answer = ""
    st.session_state.pending_answer_event_logged = False
    st.rerun()


# -----------------------------------------------------------------------------
# INTERVIEW SETUP
# -----------------------------------------------------------------------------
def render_interview_setup():
    st.markdown(
        """
        <div style="
            background:linear-gradient(120deg,#0B1220,#172554,#1E40AF);
            padding:20px 24px;
            border-radius:18px;
            margin-bottom:16px;
            color:white;
        ">
            <div style="font-size:1.25rem;font-weight:800;">🎯 Mock Interview Setup</div>
            <div style="font-size:0.88rem;color:#CBD5E1;margin-top:4px;">
                        Practice role-focused questions at your chosen level, get clear feedback after each answer, and leave with a stronger sample answer and practical next steps.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state.setup_mode == "choose":
        st.markdown("### Choose how to set up")
        st.caption(
            "Voice setup is guided by the interviewer. Use Wispr Flow to answer; "
            "the interviewer confirms your profile and asks before starting."
        )
        voice_col, manual_col = st.columns(2, gap="large")
        with voice_col:
            if st.button(
                "🎙️ Set up by voice",
                type="primary",
                use_container_width=True,
                key="choose_voice_setup",
            ):
                _start_voice_setup()
        with manual_col:
            if st.button(
                "⌨️ Set up manually",
                use_container_width=True,
                key="choose_manual_setup",
            ):
                st.session_state.setup_mode = "manual"
                st.rerun()
        return

    if st.session_state.setup_mode == "voice":
        _render_voice_setup()
        return

    with st.container(border=True):
        st.markdown("### Configure your interview")
        st.caption("Enter the same profile the voice setup collects.")
        experience_unit = st.radio(
            "Experience unit",
            ("Years", "Months"),
            horizontal=True,
            key="manual_experience_unit",
        )
        experience_value = (
            float(st.session_state.years_experience)
            if experience_unit == "Years"
            else float(round(float(st.session_state.years_experience) * 12))
        )
        with st.form("manual_interview_setup"):
            role = st.text_input(
                "Target role",
                placeholder="e.g. AI engineer",
                max_chars=120,
                key="manual_target_role",
            )
            col1, col2 = st.columns(2)
            with col1:
                experience_amount = st.number_input(
                    f"Relevant experience ({experience_unit.lower()})",
                    min_value=0.0,
                    max_value=60.0 if experience_unit == "Years" else 720.0,
                    value=experience_value,
                    step=0.5 if experience_unit == "Years" else 1.0,
                )
                difficulty = st.selectbox(
                    "Interview difficulty",
                    DIFFICULTIES,
                    index=_safe_index(DIFFICULTIES, st.session_state.level),
                )
                question_count = st.slider(
                    "Number of questions",
                    min_value=1,
                    max_value=10,
                    value=int(st.session_state.max_questions),
                )
            with col2:
                skills_text = st.text_input(
                    "Skills to focus on (optional)",
                    value=", ".join(st.session_state.skills),
                    placeholder=f"Skills relevant to {role or 'your target role'}",
                    help="Separate skills with commas, or leave blank for questions tailored to your role.",
                )
                language = st.selectbox(
                    "Interview language",
                    settings.SUPPORTED_LANGUAGES,
                    index=_safe_index(
                        settings.SUPPORTED_LANGUAGES,
                        st.session_state.language,
                    ),
                )
                st.caption("Questions can be set from 1 to 10; default is 5.")

            submitted = st.form_submit_button(
                "Start mock interview",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            try:
                years_experience = normalize_experience_input(
                    experience_amount,
                    experience_unit,
                )
                profile = InterviewProfile(
                    role=role,
                    years_experience=years_experience,
                    difficulty=difficulty,
                    max_questions=question_count,
                    skills=skills_text,
                    language=language,
                )
                begin_session(profile)
            except (ValidationError, ValueError) as exc:
                st.error(f"Check the interview details: {exc}")

        if st.button("Back", key="back_from_manual_setup"):
            st.session_state.setup_mode = "choose"
            st.rerun()


def _render_voice_setup() -> None:
    step = st.session_state.voice_setup_step
    step_label = (
        "Confirm your profile"
        if step == "profile_confirmation"
        else "Confirm you are ready"
        if step == "ready_confirmation"
        else "Update your profile"
        if step == "profile_correction"
        else f"Personalize your interview ({VOICE_SETUP_STEPS.index(step) + 1} of {len(VOICE_SETUP_STEPS)})"
        if step in VOICE_SETUP_STEPS
        else "Voice setup"
    )
    st.markdown(f"### 🎙️ {step_label}")
    st.caption(
        "The cursor is placed in the box automatically. Activate Wispr Flow, "
        "dictate your answer, and it submits after 5 seconds without new text."
    )
    st.info(st.session_state.voice_setup_prompt)

    if st.session_state.last_error:
        st.warning(st.session_state.last_error)
        st.session_state.last_error = ""

    if st.session_state.voice_setup_phase == "speaking":
        audio_b64 = (
            base64.b64encode(st.session_state.active_audio).decode("utf-8")
            if st.session_state.active_audio
            else ""
        )
        result = voice_answer_component(
            mode="interviewer",
            audio_base64=audio_b64,
            audio_mime=st.session_state.active_audio_mime,
            audio_text=normalize_speech_text(st.session_state.voice_setup_prompt),
            audio_language=_browser_voice_language(),
            idle_seconds=5,
            key=f"voice_setup_{st.session_state.turn_nonce}",
            default=None,
            height=180,
        )
        if (
            isinstance(result, dict)
            and result.get("event") == "audio_finished"
            and st.session_state.voice_setup_phase == "speaking"
        ):
            if step == "setup_paused":
                st.session_state.voice_setup_active = False
                st.session_state.voice_setup_step = ""
                st.session_state.voice_setup_phase = ""
                st.session_state.setup_mode = "choose"
                st.rerun()
            st.session_state.voice_setup_phase = "listening"
            st.session_state.turn_nonce += 1
            st.rerun()

    elif st.session_state.voice_setup_phase == "listening":
        setup_input_key = f"voice_setup_answer_{st.session_state.turn_nonce}"
        typed_setup_answer = st.text_area(
            "Your answer · Wispr Flow dictation",
            placeholder="Speak your response using Wispr Flow...",
            height=130,
            key=setup_input_key,
        )

        _focus_interview_textarea(st.session_state.turn_nonce)
        _interview_auto_submit_timer(
            st.session_state.turn_nonce,
            idle_seconds=5,
            button_label="Submit answer",
        )

        if st.button(
            "Submit answer ➤",
            type="primary",
            use_container_width=True,
            key=f"voice_setup_submit_{st.session_state.turn_nonce}",
        ):
            clean_answer = (typed_setup_answer or "").strip()
            if clean_answer:
                token = f"setup-{st.session_state.turn_nonce}-{uuid.uuid4().hex[:8]}"
                _handle_voice_setup_answer(clean_answer, token)
                st.rerun()
            else:
                st.warning("Please dictate or type an answer before submitting.")

    if st.button("Cancel voice setup", key="cancel_voice_setup"):
        st.session_state.voice_setup_active = False
        st.session_state.voice_setup_phase = ""
        st.session_state.voice_setup_step = ""
        st.session_state.setup_mode = "choose"
        repository = InterviewRepository()
        try:
            repository.create_or_update_session(
                session_id=st.session_state.session_id,
                role=st.session_state.role or "Voice setup cancelled",
                level=st.session_state.level,
                language=st.session_state.language,
                years_experience=st.session_state.years_experience,
                skills=st.session_state.skills,
                max_questions=st.session_state.max_questions,
                status="cancelled",
            )
            repository.add_event(
                session_id=st.session_state.session_id,
                event_type="setup_cancelled",
                speaker="candidate",
                content="Voice setup cancelled.",
            )
        finally:
            repository.close()
        st.rerun()


def render_interview_history() -> None:
    st.markdown("## 🗂️ Interview history")
    st.caption(
        "Saved interview transcripts are stored locally with timestamps. "
        "Delete a session to remove its transcript and answers."
    )
    repository = InterviewRepository()
    try:
        sessions = repository.list_sessions()
    finally:
        repository.close()

    if not sessions:
        st.info("No interview history yet.")
        return

    session_by_id = {session.session_id: session for session in sessions}
    session_ids = list(session_by_id)

    def _session_label(session_id: str) -> str:
        session = session_by_id[session_id]
        role = session.role or "Interview setup"
        return (
            f"{role} · {session.level} · "
            f"{format_experience(session.years_experience)} · "
            f"{session.status} · {_format_timestamp(session.created_at)}"
        )

    selected_id = st.selectbox(
        "Choose a saved interview",
        options=session_ids,
        format_func=_session_label,
    )
    session = session_by_id[selected_id]
    repository = InterviewRepository()
    try:
        events = repository.get_events(selected_id)
        turns = repository.get_turns(selected_id)
    finally:
        repository.close()

    try:
        skills = json.loads(session.skills_json or "[]")
    except json.JSONDecodeError:
        skills = []
    st.write(
        f"**Profile:** {session.role}, "
        f"{format_experience(session.years_experience)}, "
        f"{session.level}, {session.max_questions} questions, "
        f"{', '.join(skills) or 'no skills listed'}, {session.language}"
    )

    interview_groups = group_interview_events(events)
    if not interview_groups:
        interview_groups = group_interview_turns(turns)
    for group in interview_groups:
        with st.container(border=True):
            st.markdown(f"### Question {group['number']}")
            st.markdown(f"**Question:** {group['question']['content']}")
            st.caption(_format_timestamp(group["question"]["created_at"]))

            if group["answer"]:
                st.markdown("**Candidate answer**")
                st.write(group["answer"]["content"] or "_No response recorded._")
                st.caption(_format_timestamp(group["answer"]["created_at"]))

            for followup in group["followups"]:
                st.markdown("**Follow-up question**")
                st.markdown(followup["question"]["content"])
                st.caption(_format_timestamp(followup["question"]["created_at"]))
                if followup["answer"]:
                    st.markdown("**Candidate answer**")
                    st.write(
                        followup["answer"]["content"] or "_No response recorded._"
                    )
                    st.caption(_format_timestamp(followup["answer"]["created_at"]))

            if group["feedback"] and group["feedback"]["content"]:
                st.markdown("**Interviewer feedback**")
                st.markdown(group["feedback"]["content"])
                st.caption(_format_timestamp(group["feedback"]["created_at"]))

    setup_events = [
        event
        for event in events
        if event.event_type not in INTERVIEW_EVENT_TYPES
        and event.speaker != "system"
    ]
    if setup_events:
        with st.expander("Setup and introduction", expanded=False):
            for event in setup_events:
                label = event.event_type.replace("_", " ").capitalize()
                speaker = "You" if event.speaker == "candidate" else "Interviewer"
                st.markdown(f"**{speaker} · {label}**")
                st.markdown(event.content)
                st.caption(_format_timestamp(event.created_at))

    system_events = [event for event in events if event.speaker == "system"]
    if system_events:
        with st.expander("Session notices", expanded=False):
            for event in system_events:
                st.warning(event.content)
                st.caption(_format_timestamp(event.created_at))

    if not interview_groups and not setup_events and not system_events:
        st.caption("No transcript has been recorded for this session yet.")

    if st.button("Delete this session", key=f"delete_interview_{selected_id}"):
        delete_repository = InterviewRepository()
        try:
            delete_repository.delete_session(selected_id)
        finally:
            delete_repository.close()
        st.rerun()


# -----------------------------------------------------------------------------
# SHARED NAVIGATION + PAGE ROUTING
# -----------------------------------------------------------------------------
is_live_interview = (
    st.session_state.active_feature == "Mock Interview"
    and st.session_state.interview_phase
    in {"interviewer", "candidate", "processing", "feedback"}
)

render_sidebar_navigation()

if st.session_state.active_feature == "Home":
    render_home_page(_navigate_to)

elif st.session_state.active_feature == "Topic Learning":
    render_topic_learning_page(voice_answer_component)
elif st.session_state.active_feature == "Career Story Coach":
    render_career_story_coach_page()

elif st.session_state.active_feature == "Interview History":
    render_interview_history()

else:
    if is_live_interview:
        progress_label = (
            "Introduction"
            if st.session_state.interview_audio_purpose == "introduction"
            else (
                f"Question {st.session_state.question_num} / "
                f"{st.session_state.max_questions}"
            )
        )
        st.markdown(
            f"""
            <div class="studio-topbar">
                <div>
                    <h3 style="margin:0; color:#FFFFFF;">🎙️ Live Interview Room</h3>
                    <div style="color:#CBD5E1; font-size:0.88rem;">
                        {html.escape(str(st.session_state.role))} •
                        {html.escape(str(st.session_state.level))} •
                        {html.escape(str(st.session_state.language))}
                    </div>
                </div>
                <div style="background:rgba(255,255,255,0.14); padding:0.45rem 0.9rem; border-radius:999px; font-size:0.85rem; font-weight:700;">
                    {progress_label}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if st.session_state.interview_phase == "setup" and not st.session_state.interview_ended:
        render_interview_setup()

    elif st.session_state.interview_ended or st.session_state.interview_phase == "completed":
        if st.session_state.last_error:
            st.warning(st.session_state.last_error)
            st.session_state.last_error = ""
        render_interview_report(
            role=st.session_state.role,
            level=st.session_state.level,
            language=st.session_state.language,
            years_experience=st.session_state.years_experience,
            skills=st.session_state.skills,
            max_questions=st.session_state.max_questions,
            overall_summary=st.session_state.overall_summary,
            transcript=st.session_state.transcript,
            on_restart=lambda: begin_session(_profile_from_state()),
            on_change_settings=reset_to_settings,
        )

    else:
        phase = st.session_state.interview_phase
        if phase == "processing":
            st.markdown(
                f"""
                <div class="processing-banner">
                    <div style="font-size:1.02rem; font-weight:800;">⚙️ AI Interviewer is working</div>
                    <div style="font-size:0.9rem; margin-top:0.25rem;">
                        {html.escape(st.session_state.processing_stage or 'Please wait...')}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif phase == "interviewer":
            if st.session_state.interview_audio_purpose == "introduction":
                st.markdown(
                    '<div class="info-banner">🔊 <b>Getting started:</b> Listen to the interview overview. '
                    "Your first question will follow.</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="info-banner">🔊 <b>Interviewer turn:</b> Listen to the question. '
                    "Your answer panel activates when it finishes.</div>",
                    unsafe_allow_html=True,
                )
        elif phase == "candidate":
            st.success(
                "Your turn — the cursor is placed in the box automatically. Speak your answer with Wispr Flow."
            )
        elif phase == "feedback":
            st.success(
                f"Your answer to Question {st.session_state.question_num} "
                "has been reviewed."
            )

        if st.session_state.last_error:
            st.warning(st.session_state.last_error)
            st.session_state.last_error = ""

        if phase == "processing" and st.session_state.pending_answer:
            answer_to_process = st.session_state.pending_answer
            force_eval = bool(st.session_state.force_eval_next)
            st.session_state.pending_answer = ""
            st.session_state.force_eval_next = False
            process_answer(answer_to_process, force_eval=force_eval)
            st.rerun()

        is_processing = phase == "processing"
        is_interviewer_turn = phase == "interviewer" and bool(st.session_state.audio_playing)
        is_candidate_turn = phase == "candidate"

        left_col, right_col = st.columns(2, gap="large")

        with left_col:
            ai_card_class = (
                "split-card split-card-active-ai"
                if is_interviewer_turn
                else "split-card"
            )
            ai_status = (
                "🔊 Listen to the interviewer"
                if is_interviewer_turn
                else "Interviewer"
            )
            if st.session_state.interview_audio_purpose == "introduction":
                turn_label = "Interview introduction"
            elif st.session_state.interview_audio_purpose == "repeat":
                turn_label = f"Repeat • Question {st.session_state.question_num}"
            elif st.session_state.is_followup_turn:
                turn_label = f"Follow-up • Question {st.session_state.question_num}"
            else:
                turn_label = (
                    f"Question {st.session_state.question_num} of "
                    f"{st.session_state.max_questions}"
                )
            safe_question = html.escape(str(st.session_state.current_question))

            st.markdown(
                f"""
                <div class="{ai_card_class}">
                    <div>
                        <div class="peer-header">
                            <div class="peer-identity">
                                <div class="peer-avatar avatar-ai">👔</div>
                                <div>
                                    <div style="font-weight:800; font-size:1.05rem; color:#0F172A;">Interviewer</div>
                                    <div style="font-size:0.8rem; color:#64748B; font-weight:600;">{turn_label}</div>
                                </div>
                            </div>
                            {_wave_html('wave-active-ai' if is_interviewer_turn else '')}
                        </div>
                        <div style="font-size:0.82rem; font-weight:700; color:#4338CA; margin-bottom:0.35rem;">{ai_status}</div>
                        <div class="question-bubble">“{safe_question}”</div>
                    </div>
                    <div style="font-size:0.82rem; color:#64748B;">
                        {"Review your feedback before continuing." if phase == "feedback" else "Take your time. Say “repeat question” or use the Repeat question button to hear it again."}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if is_interviewer_turn:
                audio_b64 = (
                    base64.b64encode(st.session_state.active_audio).decode("utf-8")
                    if st.session_state.active_audio
                    else ""
                )
                audio_result = voice_answer_component(
                    mode="interviewer",
                    audio_base64=audio_b64,
                    audio_mime=st.session_state.active_audio_mime,
                    audio_text=normalize_speech_text(st.session_state.current_question),
                    audio_language=_browser_voice_language(),
                    idle_seconds=5,
                    key=f"voice_interaction_{st.session_state.turn_nonce}",
                    default=None,
                    height=180,
                )
                if (
                    isinstance(audio_result, dict)
                    and audio_result.get("event") == "audio_finished"
                    and st.session_state.audio_playing
                ):
                    st.session_state.audio_playing = False
                    audio_purpose = st.session_state.interview_audio_purpose
                    if audio_purpose == "introduction":
                        try:
                            ask_new_question(1)
                        except Exception as exc:
                            _handle_interview_start_failure(exc)
                    else:
                        _set_phase("candidate")
                    st.rerun()

            if is_candidate_turn:
                if st.button(
                    "🔁 Repeat question",
                    key=f"repeat_question_{st.session_state.turn_nonce}",
                    use_container_width=True,
                ):
                    repeat_current_question()
                    st.rerun()

        with right_col:
            if is_processing:
                candidate_card_class = "split-card split-card-processing"
                candidate_status = "⚙️ Your answer is being processed"
                candidate_wave = ""
            elif phase == "feedback":
                candidate_card_class = "split-card"
                candidate_status = "Your answer feedback"
                candidate_wave = ""
            elif is_candidate_turn:
                candidate_card_class = "split-card split-card-active-user"
                candidate_status = "🟢 Your turn — cursor is active for Wispr Flow"
                candidate_wave = "wave-active-user"
            else:
                candidate_card_class = "split-card"
                candidate_status = "⏳ Waiting for the interviewer"
                candidate_wave = ""

            st.markdown(
                f"""
                <div class="{candidate_card_class}" style="min-height:auto; margin-bottom:0.65rem;">
                    <div>
                        <div class="peer-header">
                            <div class="peer-identity">
                                <div class="peer-avatar avatar-user">🧑🏽‍💻</div>
                                <div>
                                    <div style="font-weight:800; font-size:1.05rem; color:#0F172A;">You • Candidate</div>
                                    <div style="font-size:0.8rem; color:#64748B; font-weight:600;">Wispr Flow Dictation</div>
                                </div>
                            </div>
                            {_wave_html(candidate_wave)}
                        </div>
                        <div style="font-size:0.9rem; font-weight:700; color:#0F172A;">{candidate_status}</div>
                        <div style="font-size:0.83rem; color:#475569; margin-top:0.45rem;">
                            {"Review your score, feedback, and stronger sample answer below." if phase == "feedback" else "The cursor is placed in the box automatically. Activate Wispr Flow and speak naturally — after 5 seconds without new text, your answer submits automatically."}
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if phase == "feedback":
                st.markdown(
                    f"### Feedback for Question {st.session_state.question_num}"
                )
                st.markdown(st.session_state.feedback)
                if st.session_state.main_questions_asked < st.session_state.max_questions:
                    next_question_num = st.session_state.main_questions_asked + 1
                    if st.button(
                        f"Continue to Question {next_question_num}",
                        type="primary",
                        width="stretch",
                        key=f"continue_after_feedback_{st.session_state.question_num}",
                    ):
                        try:
                            ask_new_question(next_question_num)
                        except Exception as exc:
                            st.session_state.last_error = (
                                "Your answer was evaluated, but the next question "
                                f"could not be generated: {exc}"
                            )
                            _record_event(
                                "system_error",
                                "system",
                                st.session_state.last_error,
                            )
                            generate_final_report()
                        st.rerun()
            elif is_candidate_turn:
                answer_key = f"mi_answer_input_{st.session_state.turn_nonce}"
                typed_answer = st.text_area(
                    "Your answer · Wispr Flow dictation",
                    value=st.session_state.pending_answer,
                    placeholder="Speak your answer using Wispr Flow...",
                    height=165,
                    key=answer_key,
                )

                _focus_interview_textarea(st.session_state.turn_nonce)
                _interview_auto_submit_timer(
                    st.session_state.turn_nonce,
                    idle_seconds=5,
                    button_label="Submit answer",
                )

                if st.button(
                    "Submit answer ➤",
                    type="primary",
                    use_container_width=True,
                    key=f"mi_submit_btn_{st.session_state.turn_nonce}",
                ):
                    answer = (typed_answer or "").strip()
                    if answer:
                        process_answer(answer)
                        st.rerun()
                    else:
                        st.warning("Please dictate or type an answer before submitting.")

            elif phase != "feedback":
                st.info(
                    "The candidate input activates automatically after the interviewer finishes asking the question."
                )