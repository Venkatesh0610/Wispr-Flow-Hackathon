
import html
import re
import uuid

import streamlit as st
import streamlit.components.v1 as components
from langchain_core.messages import HumanMessage

from llm.model import get_llm
from voice.tts import synthesize_speech


# ============================================================
# CONFIGURATION
# ============================================================

PROFILE_STEPS = [
    {
        "key": "target_role",
        "title": "Target Job Role",
        "question": "What job role are you preparing for?",
        "hint": "For example: Senior Python Backend Developer, GenAI Engineer, or ML Engineer.",
    },
    {
        "key": "projects",
        "title": "Projects",
        "question": "Tell me about the important projects you have worked on.",
        "hint": "Explain the project, its purpose, your contribution, and the technologies you used.",
    },
    {
        "key": "skills",
        "title": "Technical Skills",
        "question": "Which technical skills and tools are you comfortable working with?",
        "hint": "For example: Python, FastAPI, LangChain, LangGraph, RAG, LLMs, and cloud platforms.",
    },
    {
        "key": "experience",
        "title": "Work Experience",
        "question": "Tell me about your professional work experience.",
        "hint": "Mention your companies, roles, responsibilities, and important achievements.",
    },
]

PRACTICE_MODES = [
    "Project Explanation",
    "Work Experience",
    "Skill Revision",
]


# ============================================================
# SESSION STATE
# ============================================================

def _init_csc_state():
    defaults = {
        "csc_profile": {
            "target_role": "",
            "projects": "",
            "skills": "",
            "experience": "",
        },
        "csc_onboarding_step": 0,
        "csc_onboarding_complete": False,
        "csc_onboarding_input_nonce": 0,
        "csc_practice_input_nonce": 0,
        "csc_pending_profile_response": "",
        "csc_pending_practice_answer": "",
        "csc_question": "",
        "csc_mode": "Project Explanation",
        "csc_evaluation": "",
        "csc_followup": "",
        "csc_history": [],
        "csc_language": "English",
        "csc_practice_started": False,
        "csc_profile_confirmed": False,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


# ============================================================
# LLM HELPERS
# ============================================================

def _csc_invoke(prompt: str) -> str:
    """Call the configured LLM and return its text response."""
    try:
        llm = get_llm()
        response = llm.invoke([HumanMessage(content=prompt)])

        content = getattr(response, "content", response)
        if isinstance(content, list):
            content = " ".join(
                str(item.get("text", item)) if isinstance(item, dict)
                else str(item)
                for item in content
            )

        return str(content).strip()

    except Exception as exc:
        return f"AI response could not be generated: {exc}"


def _profile_context() -> str:
    profile = st.session_state.csc_profile

    return f"""
Candidate Profile

Target Role:
{profile.get("target_role", "")}

Projects:
{profile.get("projects", "")}

Technical Skills:
{profile.get("skills", "")}

Work Experience:
{profile.get("experience", "")}
"""


def _generate_question(mode: str, profile: dict, language: str) -> str:
    profile_text = _profile_context()

    mode_instructions = {
        "Project Explanation": """
Ask one realistic interview question about one of the candidate's
projects. Focus on architecture, problem-solving, personal contribution,
technical decisions, challenges, or results.
""",
        "Work Experience": """
Ask one interview question about the candidate's professional experience.
Focus on responsibilities, ownership, collaboration, challenges,
problem-solving, and measurable impact where available.
""",
        "Skill Revision": """
Ask one technical interview question based on the candidate's listed
technical skills. Prefer practical, scenario-based questions.
""",
    }

    prompt = f"""
You are a friendly but technically strong senior interviewer.

Candidate profile:
{profile_text}

Practice mode:
{mode}

Instructions:
{mode_instructions.get(mode, "")}

Language:
Ask the question in {language}. Keep common technical terms in English.

Rules:
- Ask exactly ONE question.
- Make the question relevant to the candidate's actual profile.
- Do not invent projects, technologies, achievements, or experience.
- Do not provide the answer.
- Keep the question clear and conversational.

Return only the interview question.
"""

    return _csc_invoke(prompt)


def _evaluate_answer(
    mode: str,
    question: str,
    answer: str,
    language: str,
) -> str:
    prompt = f"""
You are a senior technical interviewer and career coach.

Practice mode: {mode}
Interview question:
{question}

Candidate's original answer:
{answer}

Evaluate the answer in {language}. Keep technical terminology in English.

Use this exact structure:

### Overall Feedback
Give a short and honest assessment.

### Score
Give a score out of 10 and explain why.

### What You Did Well
List the strong points in the candidate's answer.

### What Needs Improvement
Identify missing technical details, unclear explanations,
weak structure, or unsupported claims.

### Improved Answer
Rewrite the answer in a clear, natural, interview-ready way.
Preserve the candidate's actual experience and facts.
Do not invent metrics, technologies, responsibilities, or results.

### Interview Tip
Give one practical suggestion for the next attempt.

Be constructive and specific. Do not reward incorrect technical explanations.
"""

    return _csc_invoke(prompt)


def _generate_followup(
    question: str,
    answer: str,
    language: str,
) -> str:
    prompt = f"""
You are a senior interviewer.

Previous question:
{question}

Candidate's answer:
{answer}

Ask exactly ONE useful follow-up question based on the candidate's answer.

Rules:
- Explore an unclear point or test deeper understanding.
- Do not repeat the original question.
- Do not assume facts that the candidate did not mention.
- Ask in {language}, keeping technical terms in English.
- Return only the follow-up question.
"""

    return _csc_invoke(prompt)


# ============================================================
# VOICE / FOCUS HELPERS
# ============================================================


def _focus_input(
    placeholder_text: str,
    delay_ms: int = 300,
    focus_nonce: int = 0,
):
    """Automatically focus the currently rendered Streamlit input."""

    safe_placeholder = html.escape(placeholder_text.lower())

    components.html(
        f"""
        <script>
        (function() {{
            const doc = window.parent.document;
            const targetText = "{safe_placeholder}";
            const delay = {int(delay_ms)};
            const nonce = {int(focus_nonce)};

            let attempts = 0;
            const maxAttempts = 50;

            function focusField() {{
                const fields = Array.from(
                    doc.querySelectorAll('input[type="text"]')
                );

                const target = fields.find(el =>
                    (el.placeholder || "")
                        .toLowerCase()
                        .includes(targetText)
                );

                if (!target) return false;

                // Ensure the new input is visible and enabled.
                if (
                    !target.isConnected ||
                    target.disabled ||
                    target.offsetParent === null
                ) {{
                    return false;
                }}

                target.focus();

                // Put the cursor at the end without selecting existing text.
                const length = target.value.length;

                try {{
                    target.setSelectionRange(length, length);
                }} catch (e) {{}}

                return doc.activeElement === target;
            }}

            function tryFocus() {{
                attempts++;

                if (focusField()) {{
                    return;
                }}

                if (attempts < maxAttempts) {{
                    setTimeout(tryFocus, 100);
                }}
            }}

            // A unique nonce ensures a fresh focus script for every question.
            setTimeout(tryFocus, delay);
        }})();
        </script>
        """,
        height=0,
        scrolling=False,
    )




def _csc_auto_submit_timer(
    placeholder_keyword: str,
    idle_seconds: int = 3,
):
    """
    Automatically submit the input after the user stops typing
    or dictating for the configured number of seconds.
    """

    safe_keyword = html.escape(placeholder_keyword.lower())

    components.html(
        f"""
        <div style="
            font-size:12px;
            color:#64748B;
            padding:3px 0;
        ">
            <span id="csc-timer-status">
                🎙️ Speak using Wispr Flow.
                Auto-submit after {idle_seconds}s of silence.
            </span>
        </div>

        <script>
        (function() {{
            const doc = window.parent.document;
            const idleSeconds = {int(idle_seconds)};
            const keyword = "{safe_keyword}";
            const status = document.getElementById("csc-timer-status");

            if (doc.__cscAutoSubmitHandler) {{
                doc.removeEventListener(
                    "input",
                    doc.__cscAutoSubmitHandler,
                    true
                );
            }}

            let timeoutId = null;
            let countdownId = null;
            let submitted = false;
            let lastInput = null;

            function clearTimers() {{
                if (timeoutId) clearTimeout(timeoutId);
                if (countdownId) clearInterval(countdownId);

                timeoutId = null;
                countdownId = null;
            }}

            function submitInput(input) {{
                if (
                    !input ||
                    submitted ||
                    !input.value.trim()
                ) return;

                submitted = true;
                clearTimers();

                if (status) {{
                    status.textContent = "Submitting your response...";
                }}

                input.focus();

                input.dispatchEvent(new KeyboardEvent("keydown", {{
                    key: "Enter",
                    code: "Enter",
                    keyCode: 13,
                    which: 13,
                    bubbles: true,
                    cancelable: true
                }}));

                input.dispatchEvent(new KeyboardEvent("keyup", {{
                    key: "Enter",
                    code: "Enter",
                    keyCode: 13,
                    which: 13,
                    bubbles: true,
                    cancelable: true
                }}));
            }}

            function handleInput(event) {{
                const input = event.target;

                if (
                    !input ||
                    input.tagName !== "INPUT" ||
                    !input.placeholder ||
                    !input.placeholder.toLowerCase().includes(keyword)
                ) {{
                    return;
                }}

                if (!input.value.trim()) {{
                    clearTimers();

                    if (status) {{
                        status.textContent =
                            "🎙️ Speak using Wispr Flow.";
                    }}

                    return;
                }}

                submitted = false;
                lastInput = input;

                clearTimers();

                let remaining = idleSeconds;

                if (status) {{
                    status.textContent =
                        "Response detected. Auto-submit in " +
                        remaining + "s...";
                }}

                countdownId = setInterval(() => {{
                    remaining--;

                    if (status && remaining > 0) {{
                        status.textContent =
                            "Auto-submit in " + remaining + "s...";
                    }}
                }}, 1000);

                timeoutId = setTimeout(() => {{
                    submitInput(lastInput);
                }}, idleSeconds * 1000);
            }}

            doc.__cscAutoSubmitHandler = handleInput;

            doc.addEventListener(
                "input",
                handleInput,
                true
            );
        }})();
        </script>
        """,
        height=35,
        scrolling=False,
    )



# ============================================================
# PROFILE ONBOARDING CALLBACKS
# ============================================================

def _submit_profile_response(widget_key: str, step_index: int):
    """Save the current spoken response and move to the next question."""
    response = st.session_state.get(widget_key, "").strip()

    if not response:
        return

    step = PROFILE_STEPS[step_index]
    st.session_state.csc_profile[step["key"]] = response

    st.session_state.csc_pending_profile_response = response
    st.session_state.csc_onboarding_step = step_index + 1
    st.session_state.csc_onboarding_input_nonce += 1

    if st.session_state.csc_onboarding_step >= len(PROFILE_STEPS):
        st.session_state.csc_onboarding_complete = True


def _reset_profile_onboarding():
    st.session_state.csc_profile = {
        "target_role": "",
        "projects": "",
        "skills": "",
        "experience": "",
    }
    st.session_state.csc_onboarding_step = 0
    st.session_state.csc_onboarding_complete = False
    st.session_state.csc_profile_confirmed = False
    st.session_state.csc_onboarding_input_nonce += 1
    st.session_state.csc_practice_started = False
    st.session_state.csc_question = ""
    st.session_state.csc_evaluation = ""
    st.session_state.csc_followup = ""


# ============================================================
# PRACTICE CALLBACKS
# ============================================================

def _submit_practice_answer(widget_key: str):
    answer = st.session_state.get(widget_key, "").strip()

    if not answer:
        return

    st.session_state.csc_pending_practice_answer = answer
    st.session_state.csc_practice_input_nonce += 1


def _speak(text: str, language: str = "English"):
    """Optional TTS. If synthesis fails, keep the text experience usable."""
    try:
        audio = synthesize_speech(text, language=language)

        if audio:
            st.audio(audio)

    except Exception:
        # TTS is optional; the written question remains visible.
        pass


# ============================================================
# PROFILE REVIEW
# ============================================================

def _render_profile_review():
    profile = st.session_state.csc_profile

    st.markdown("### Review Your Career Profile")
    st.caption(
        "Your spoken responses have been organized into a candidate profile. "
        "Review the details before starting interview practice."
    )

    labels = {
        "target_role": "Target Job Role",
        "projects": "Projects",
        "skills": "Technical Skills",
        "experience": "Work Experience",
    }

    for key, label in labels.items():
        st.markdown(f"**{label}**")
        st.write(profile.get(key) or "Not provided")

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Start Again",
            use_container_width=True,
            key="csc_restart_profile",
        ):
            _reset_profile_onboarding()
            st.rerun()

    with col2:
        if st.button(
            "Confirm Profile",
            type="primary",
            use_container_width=True,
            key="csc_confirm_profile",
        ):
            st.session_state.csc_profile_confirmed = True
            st.rerun()


# ============================================================
# CONVERSATIONAL PROFILE SETUP
# ============================================================

def _render_profile_onboarding():
    step_index = st.session_state.csc_onboarding_step

    st.markdown("### Let's Build Your Career Profile")
    st.write(
        "I'll ask you a few questions about your career. "
        "You can speak your answers using Wispr Flow."
    )

    completed = min(step_index, len(PROFILE_STEPS))

    st.progress(
        completed / len(PROFILE_STEPS),
        text=f"Profile setup: {completed} of {len(PROFILE_STEPS)} completed",
    )

    if st.session_state.csc_onboarding_complete:
        _render_profile_review()
        return

    step = PROFILE_STEPS[step_index]

    st.markdown(
        f"""
        <div style="
            background:linear-gradient(135deg,#111827,#312E81);
            color:white;
            padding:22px;
            border-radius:16px;
            margin:12px 0;
        ">
            <div style="font-size:12px;opacity:.75;">
                PROFILE QUESTION {step_index + 1} OF {len(PROFILE_STEPS)}
            </div>
            <div style="
                font-size:21px;
                font-weight:700;
                margin-top:10px;
            ">
                {html.escape(step["question"])}
            </div>
            <div style="
                font-size:13px;
                opacity:.8;
                margin-top:10px;
            ">
                {html.escape(step["hint"])}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    widget_key = (
        f"csc_profile_input_"
        f"{st.session_state.csc_onboarding_input_nonce}"
    )

    placeholder = "Speak your response using Wispr Flow..."

    st.text_input(
        "Your response",
        key=widget_key,
        placeholder=placeholder,
        label_visibility="collapsed",
        on_change=_submit_profile_response,
        args=(widget_key, step_index),
    )

    _focus_input(
    "Speak your response using Wispr Flow",
    delay_ms=300,
    focus_nonce=st.session_state.csc_onboarding_input_nonce,
)

    _csc_auto_submit_timer(
        "Speak your response using Wispr Flow",
        idle_seconds=3,
    )

    st.button(
        "Submit Response",
        type="primary",
        use_container_width=True,
        disabled=not st.session_state.get(widget_key, "").strip(),
        on_click=_submit_profile_response,
        args=(widget_key, step_index),
        key=f"csc_profile_submit_{step_index}",
    )

    st.caption(
        "Tip: Activate Wispr Flow, speak naturally, and pause when you finish. "
        "Your response will be submitted after 5 seconds of inactivity."
    )


# ============================================================
# PRACTICE QUESTION
# ============================================================

def _start_practice(mode: str):
    question = _generate_question(
        mode=mode,
        profile=st.session_state.csc_profile,
        language=st.session_state.csc_language,
    )

    st.session_state.csc_mode = mode
    st.session_state.csc_question = question
    st.session_state.csc_evaluation = ""
    st.session_state.csc_followup = ""
    st.session_state.csc_pending_practice_answer = ""
    st.session_state.csc_practice_started = True
    st.session_state.csc_practice_input_nonce += 1


def _render_practice_setup():
    st.markdown("### Choose Your Practice Mode")

    mode = st.radio(
        "What would you like to practise?",
        PRACTICE_MODES,
        horizontal=True,
        key="csc_selected_mode",
    )

    language = st.selectbox(
        "Preferred response language",
        ["English", "Telugu", "Hindi", "Hinglish"],
        key="csc_selected_language",
    )

    if st.button(
        "Start Practice",
        type="primary",
        use_container_width=True,
    ):
        st.session_state.csc_language = language

        with st.spinner("Preparing your interview question..."):
            _start_practice(mode)

        st.rerun()


# ============================================================
# PRACTICE SESSION
# ============================================================

def _render_practice_session():
    question = st.session_state.csc_question
    mode = st.session_state.csc_mode

    st.markdown(f"### {mode}")

    st.markdown(
        f"""
        <div style="
            padding:20px;
            background:#EEF2FF;
            border:1px solid #C7D2FE;
            border-radius:14px;
            color:#1E1B4B;
        ">
            <div style="font-size:12px;font-weight:700;">
                AI INTERVIEWER
            </div>
            <div style="
                font-size:19px;
                font-weight:650;
                margin-top:10px;
            ">
                {html.escape(question)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("🔊 Read Question", key="csc_read_question"):
        _speak(question, st.session_state.csc_language)

    st.markdown("#### Your Answer")

    answer_key = (
        f"csc_practice_answer_"
        f"{st.session_state.csc_practice_input_nonce}"
    )

    placeholder = "Speak your response using Wispr Flow..."

    st.text_input(
        "Your interview answer",
        key=answer_key,
        placeholder=placeholder,
        label_visibility="collapsed",
        on_change=_submit_practice_answer,
        args=(answer_key,),
    )

    _focus_input(
    "Speak your response using Wispr Flow",
    delay_ms=300,
    focus_nonce=st.session_state.csc_practice_input_nonce,
)

    _csc_auto_submit_timer(
        "Speak your response using Wispr Flow",
        idle_seconds=3,
    )
    st.button(
        "Submit Answer",
        type="primary",
        use_container_width=True,
        disabled=not st.session_state.get(answer_key, "").strip(),
        on_click=_submit_practice_answer,
        args=(answer_key,),
        key=f"csc_answer_submit_{st.session_state.csc_practice_input_nonce}",
    )

    pending_answer = st.session_state.csc_pending_practice_answer

    if pending_answer:
        with st.spinner("Evaluating your answer..."):
            evaluation = _evaluate_answer(
                mode=mode,
                question=question,
                answer=pending_answer,
                language=st.session_state.csc_language,
            )

            followup = _generate_followup(
                question=question,
                answer=pending_answer,
                language=st.session_state.csc_language,
            )

        st.session_state.csc_evaluation = evaluation
        st.session_state.csc_followup = followup

        st.session_state.csc_history.append({
            "mode": mode,
            "question": question,
            "answer": pending_answer,
            "evaluation": evaluation,
        })

        st.session_state.csc_pending_practice_answer = ""
        st.rerun()

    if st.session_state.csc_evaluation:
        st.divider()
        st.markdown("### AI Evaluation")
        st.markdown(st.session_state.csc_evaluation)

        if st.session_state.csc_followup:
            st.divider()
            st.markdown("### Follow-up Question")
            st.info(st.session_state.csc_followup)

        col1, col2 = st.columns(2)

        with col1:
            if st.button(
                "Try Another Question",
                use_container_width=True,
            ):
                with st.spinner("Preparing your next question..."):
                    _start_practice(mode)
                st.rerun()

        with col2:
            if st.button(
                "Practise Follow-up",
                type="primary",
                use_container_width=True,
                disabled=not st.session_state.csc_followup,
            ):
                st.session_state.csc_question = (
                    st.session_state.csc_followup
                )
                st.session_state.csc_evaluation = ""
                st.session_state.csc_followup = ""
                st.session_state.csc_practice_input_nonce += 1
                st.rerun()

    if st.button("Back to Practice Modes", key="csc_back_modes"):
        st.session_state.csc_practice_started = False
        st.session_state.csc_evaluation = ""
        st.session_state.csc_followup = ""
        st.session_state.csc_question = ""
        st.session_state.csc_pending_practice_answer = ""
        st.rerun()


# ============================================================
# MAIN PAGE
# ============================================================

def render_career_story_coach_page():
    _init_csc_state()

    st.markdown(
        """
        <div style="
            padding:24px;
            border-radius:18px;
            background:linear-gradient(120deg,#0F172A,#312E81);
            color:white;
            margin-bottom:20px;
        ">
            <div style="
                font-size:12px;
                letter-spacing:1.5px;
                opacity:.75;
                font-weight:700;
            ">
                VOICELEARN AI
            </div>
            <div style="
                font-size:28px;
                font-weight:800;
                margin-top:8px;
            ">
                Career Story Coach
            </div>
            <div style="
                font-size:14px;
                opacity:.85;
                margin-top:8px;
            ">
                Speak your experience. Build your story.
                Practise with AI.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not st.session_state.csc_onboarding_complete:
        _render_profile_onboarding()
        return

    if not st.session_state.csc_profile_confirmed:
        _render_profile_review()
        return

    st.success("Your career profile is ready.")

    with st.expander("View Candidate Profile"):
        profile = st.session_state.csc_profile
        st.markdown(f"**Target Role:** {profile['target_role']}")
        st.markdown(f"**Projects:** {profile['projects']}")
        st.markdown(f"**Skills:** {profile['skills']}")
        st.markdown(f"**Experience:** {profile['experience']}")

        if st.button("Rebuild My Profile", key="csc_rebuild_profile"):
            _reset_profile_onboarding()
            st.rerun()

    st.divider()

    if st.session_state.csc_practice_started:
        _render_practice_session()
    else:
        _render_practice_setup()
