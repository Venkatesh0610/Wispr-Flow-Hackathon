import html
import re
import uuid
import streamlit as st
import streamlit.components.v1 as components
from langchain_core.messages import HumanMessage
from llm.model import get_llm
from voice.tts import synthesize_speech


def _focus_topic_input(nonce: int, delay_ms: int = 160):
    """Places the input cursor automatically inside the Topic Learning text input."""
    st.html(
        f"""
        <script>
        (function() {{
            const nonce = "{nonce}";
            const doc = document;
            function focusBox() {{
                const inputs = Array.from(
                    doc.querySelectorAll('input[type="text"], textarea')
                ).filter((el) => {{
                    const rect = el.getBoundingClientRect();
                    const label = (
                        el.getAttribute("aria-label") || ""
                    ).toLowerCase();

                    const placeholder = (
                        el.placeholder || ""
                    ).toLowerCase();

                    return rect.width > 0 &&
                        rect.height > 0 &&
                        (
                            label.includes("topic") ||
                            label.includes("dictate") ||
                            placeholder.includes("topic")
                        );
                }});

                if (inputs.length > 0) {{
                    const target = inputs[0];

                    if (
                        target.dataset.tlFocusedNonce !== nonce ||
                        doc.activeElement !== target
                    ) {{
                        target.dataset.tlFocusedNonce = nonce;

                        try {{
                            target.focus({{ preventScroll: true }});
                        }} catch (e) {{
                            target.focus();
                        }}
                    }}
                }}
            }}

            setTimeout(focusBox, {int(delay_ms)});
            setTimeout(focusBox, {int(delay_ms) + 250});
        }})();
        </script>
        """,
        unsafe_allow_javascript=True,
    )



def _topic_auto_submit_timer(idle_seconds: int = 5):
    """Submit the topic using the input's native Enter-key event."""

    components.html(
        f"""
        <div style="
            display:flex;
            align-items:center;
            gap:10px;
            font-family:Arial,sans-serif;
            color:#64748B;
            font-size:13px;
            padding:5px 0;
        ">
            <span id="tl-timer-icon">🎙️</span>
            <span id="tl-timer-status">Waiting for your voice input...</span>
            <span id="tl-timer-count" style="
                display:none;
                background:#EEF2FF;
                color:#4338CA;
                padding:4px 10px;
                border-radius:20px;
                font-weight:800;
            "></span>
        </div>

        <script>
        (function() {{
            const doc = window.parent.document;
            const idleSeconds = {int(idle_seconds)};

            const status = document.getElementById("tl-timer-status");
            const count = document.getElementById("tl-timer-count");
            const icon = document.getElementById("tl-timer-icon");

            let timer = null;
            let countdown = null;
            let lastInputTime = 0;
            let submitted = false;

            function findTopicInput() {{
                return Array.from(
                    doc.querySelectorAll('input[type="text"]')
                ).find(input =>
                    (input.placeholder || "")
                        .toLowerCase()
                        .includes("speak a topic")
                );
            }}

            function resetTimers() {{
                clearTimeout(timer);
                clearInterval(countdown);
            }}

            function submitTopic() {{
                if (submitted) return;

                const input = findTopicInput();

                if (!input || !input.value.trim()) {{
                    status.textContent = "Waiting for your voice input...";
                    icon.textContent = "🎙️";
                    count.style.display = "none";
                    return;
                }}

                submitted = true;
                resetTimers();

                status.textContent = "Submitting your topic...";
                icon.textContent = "🚀";
                count.style.display = "none";

                // Focus the Streamlit input.
                input.focus();

                // Dispatch Enter key events.
                const enterEvent = new KeyboardEvent("keydown", {{
                    key: "Enter",
                    code: "Enter",
                    keyCode: 13,
                    which: 13,
                    bubbles: true,
                    cancelable: true
                }});

                input.dispatchEvent(enterEvent);

                input.dispatchEvent(
                    new KeyboardEvent("keyup", {{
                        key: "Enter",
                        code: "Enter",
                        keyCode: 13,
                        which: 13,
                        bubbles: true,
                        cancelable: true
                    }})
                );
            }}

            function updateCountdown() {{
                if (!lastInputTime || submitted) return;

                const elapsed = (Date.now() - lastInputTime) / 1000;
                const remaining = Math.max(0, idleSeconds - elapsed);

                count.textContent = Math.ceil(remaining) + "s";

                if (remaining <= 0) {{
                    submitTopic();
                }}
            }}

            function handleInput(event) {{
                const input = findTopicInput();

                if (!input || event.target !== input) return;

                if (!input.value.trim()) {{
                    resetTimers();
                    lastInputTime = 0;
                    submitted = false;

                    status.textContent = "Waiting for your voice input...";
                    icon.textContent = "🎙️";
                    count.style.display = "none";
                    return;
                }}

                submitted = false;
                lastInputTime = Date.now();

                resetTimers();

                status.textContent = "Input detected. Auto-submit in:";
                icon.textContent = "⏳";
                count.style.display = "inline-block";
                count.textContent = idleSeconds + "s";

                countdown = setInterval(updateCountdown, 200);
                timer = setTimeout(submitTopic, idleSeconds * 1000);
            }}

            if (doc.__tlAutoSubmitHandler) {{
                doc.removeEventListener(
                    "input",
                    doc.__tlAutoSubmitHandler,
                    true
                );
            }}

            doc.__tlAutoSubmitHandler = handleInput;

            doc.addEventListener("input", handleInput, true);

        }})();
        </script>
        """,
        height=48,
        scrolling=False,
    )





def _build_topic_prompt(
    topic: str,
    depth: str,
    language: str,
    prior_qa: list[dict],
) -> str:

    context_block = "No previous learning context is available."

    if prior_qa:
        recent = prior_qa[-5:]

        history_lines = "\n".join(
            f"- Topic: {item.get('topic', 'Unknown')}\n"
            f"  What was explained: {item.get('summary_line', 'Not available')}"
            for item in recent
        )

        context_block = f"""
Recent Learning History:
{history_lines}

Use this history to:
- Avoid unnecessarily repeating previously explained concepts.
- Connect the current topic with previously learned concepts.
- Identify areas where the learner may still need clarification.
"""

    return f"""
You are VoiceLearn AI, an intelligent, friendly and personalized
technical learning tutor.

Your mission is to help students understand technical concepts,
especially beginners and students preparing for IT careers.

LEARNER INPUT:
"{topic}"

LEARNING PREFERENCES:
- Explanation depth: {depth}
- Preferred language: {language}

{context_block}

YOUR TEACHING APPROACH:

1. Understand the learner's intention.
   - If the input is a topic, teach the concept from the appropriate level.
   - If it is a question, answer the question directly.
   - If it is a doubt or misconception, identify and correct it.
   - If it is related to a previously learned topic, connect both concepts.

2. Adapt the explanation to the selected depth:
   - Beginner: Use simple words, basic examples and minimal jargon.
   - Intermediate: Explain how it works, important terminology and practical examples.
   - Advanced: Cover internal working, technical details, trade-offs and real-world applications.

3. Language instructions:
   - Respond entirely in {language}.
   - If the language is Hinglish, use natural Hindi-English conversation.
   - Keep commonly used technical terms such as Python, API, Function,
     Database, Machine Learning and RAG in English.
   - Do not translate technical terms unnecessarily.

4. Personalized teaching:
   - Use the recent learning history when relevant.
   - Do not assume the learner already understands advanced concepts.
   - Break difficult concepts into smaller steps.
   - If a misconception is detected, explain why it is incorrect
     and provide the correct understanding.
   - Never invent information about the learner's previous answers.

RESPONSE FORMAT:

### 1. Big Picture (Understand the Concept)
Explain the concept in 2-4 short sentences.
Start with what it is and why it is useful.

### 2. How It Works
Explain the working process step by step.
Use a simple technical example or short code snippet when appropriate.
Avoid unnecessary complexity.

### 3. Everyday Analogy & Practical Example
Give one relatable real-world analogy.
Then connect that analogy to the actual technical concept.

### 4. Key Pointers to Remember
Provide 3-5 important takeaways.
Keep each point short and easy to remember.

### 5. Common Mistake to Avoid
Mention one common beginner misunderstanding.
Clarify the correct concept.

### 6. Quick Check for You
Ask exactly ONE question to test the learner's understanding.
Make it relevant to the explanation.
Do not provide the answer to the question.

IMPORTANT INTERACTION RULES:

- Do not ask multiple questions at once.
- Do not immediately reveal the answer to the quick-check question.
- Encourage the learner to answer in their own words.
- Keep paragraphs short and suitable for voice narration.
- Avoid unnecessary introductions and repetitive conclusions.
- Use Markdown headings and bullet points.
- Do not claim that the learner has mastered a concept without evidence.

Your ultimate goal is not just to provide information.
It is to make the learner understand, remember and confidently
apply the concept in real-world situations.
"""



def _explain_topic(
    topic: str,
    depth: str,
    language: str,
    prior_qa: list[dict],
    voice: str | None = None,
) -> tuple[str, bytes | None, str]:
    prompt = _build_topic_prompt(topic=topic, depth=depth, language=language, prior_qa=prior_qa)
    try:
        llm = get_llm(temperature=0.4)
        response = llm.invoke([HumanMessage(content=prompt)])
        explanation = response.content if isinstance(response.content, str) else str(response.content)
        explanation = explanation.strip()
    except Exception:
        explanation = (
            f"### 1. Big Picture (In Plain Words)\n"
            f"**{topic}** is easier to grasp when broken into small pieces. At its core, it solves a specific problem by connecting inputs, logic, and clear outcomes.\n\n"
            f"### 2. Everyday Analogy & Example\n"
            f"Think of it like a well-organized recipe: each step has a clear input, a focused job, and a predictable result.\n\n"
            f"### 3. Key Pointers to Remember\n"
            f"* Start with *what problem* it solves before worrying about edge cases.\n"
            f"* Trace one simple example end to end.\n"
            f"* Connect the concept to a practical project or interview scenario.\n\n"
            f"### 4. Quick Check for You\n"
            f"In your own words, how would you explain **{topic}** to a friend starting out today?"
        )

    spoken_script = re.sub(r"[#*_`>-]+", " ", explanation)
    spoken_script = re.sub(r"\s+", " ", spoken_script).strip()[:1200]

    audio_bytes = None
    mime_type = "audio/wav"
    try:
        audio_bytes, mime = synthesize_speech(spoken_script, language, voice=voice)
        if audio_bytes:
            mime_type = mime or "audio/wav"
    except Exception:
        audio_bytes = None

    return explanation, audio_bytes, mime_type


def render_topic_learning_page(voice_answer_component=None):
    defaults = {
        "tl_session_id": f"tl_{uuid.uuid4().hex[:10]}",
        "tl_depth": "Beginner-Friendly",
        "tl_language": st.session_state.get("language", "English"),
        "tl_current_topic": "",
        "tl_current_explanation": "",
        "tl_audio": None,
        "tl_audio_mime": "audio/wav",
        "tl_history": [],
        "tl_nonce": 0,
        "tl_pending_topic": "",
        "tl_scroll_to_top": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    if st.session_state.tl_scroll_to_top:
        st.html(
            """
            <script>
            (function() {
                const scrollPageToTop = () => {
                    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
                    document.documentElement.scrollTop = 0;
                    document.body.scrollTop = 0;
                };
                requestAnimationFrame(scrollPageToTop);
                setTimeout(scrollPageToTop, 80);
            })();
            </script>
            """,
            unsafe_allow_javascript=True,
        )
        st.session_state.tl_scroll_to_top = False

    st.markdown(
        """
        <div class="studio-topbar">
            <div>
                <h3 style="margin:0; color:#FFFFFF;">📚 Voice-Based Topic Learning</h3>
                <div style="color:#CBD5E1; font-size:0.88rem;">
                    Dictate any topic or question via Wispr Flow • Structured, beginner-friendly explanations
                </div>
            </div>
            <div style="background:rgba(255,255,255,0.14); padding:0.45rem 0.9rem; border-radius:999px; font-size:0.85rem; font-weight:700;">
                Topics Learned: """
        + str(len(st.session_state.tl_history))
        + """
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_depth, c_lang, c_clear = st.columns([2, 2, 1])
    with c_depth:
        st.session_state.tl_depth = st.selectbox(
            "Explanation Style",
            ["Beginner-Friendly", "Analogy-First", "Step-by-Step Technical", "Interview Prep"],
            index=["Beginner-Friendly", "Analogy-First", "Step-by-Step Technical", "Interview Prep"].index(
                st.session_state.tl_depth
            ),
            key="tl_depth_select",
        )
    with c_lang:
        langs = list(st.session_state.get("_supported_languages", ["English", "Hindi", "Hinglish"]))
        idx = langs.index(st.session_state.tl_language) if st.session_state.tl_language in langs else 0
        st.session_state.tl_language = st.selectbox(
            "Explanation Language",
            langs,
            index=idx,
            key="tl_lang_select",
        )
    with c_clear:
        st.markdown("<div style='height:1.65rem;'></div>", unsafe_allow_html=True)
        if st.button("🧹 Clear", use_container_width=True, key="tl_clear_btn"):
            st.session_state.tl_current_topic = ""
            st.session_state.tl_current_explanation = ""
            st.session_state.tl_audio = None
            st.session_state.tl_history = []
            st.session_state.tl_nonce += 1
            st.rerun()

    st.caption("Quick topics you can click or speak:")
    starter_topics = [
        "How Retrieval-Augmented Generation (RAG) works",
        "REST API vs GraphQL in simple terms",
        "What is a deadlock and how to avoid it",
        "How async/await works in Python",
    ]
    q_cols = st.columns(len(starter_topics))
    for i, sample in enumerate(starter_topics):
        if q_cols[i].button(sample, use_container_width=True, key=f"tl_sample_{i}"):
            st.session_state.tl_pending_topic = sample
            st.rerun()

    left_col, right_col = st.columns([1.05, 1.35], gap="large")

    def _on_topic_enter():
        key = f"tl_dictate_input_{st.session_state.tl_nonce}"
        val = (st.session_state.get(key) or "").strip()
        if val:
            st.session_state.tl_pending_topic = val
            st.session_state[key] = ""

    with left_col:
        st.markdown(
            """
            <div class="split-card split-card-active-user" style="min-height:auto; margin-bottom:0.75rem;">
                <div>
                    <div class="peer-header">
                        <div class="peer-identity">
                            <div class="peer-avatar avatar-user">🎙️</div>
                            <div>
                                <div style="font-weight:800; font-size:1.05rem; color:#0F172A;">Dictate Your Topic</div>
                                <div style="font-size:0.8rem; color:#64748B; font-weight:600;">Wispr Flow Voice Input</div>
                            </div>
                        </div>
                    </div>
                    <div style="font-size:0.85rem; color:#334155;">
                        The cursor is placed in the box automatically. Activate <b>Wispr Flow</b>, speak your topic or question, and press <b>Enter</b> (or click <b>Explain Topic</b>).
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        
        topic_input_key = f"tl_dictate_input_{st.session_state.tl_nonce}"

        typed_topic = st.text_input(
            "Dictate topic with Wispr Flow and press Enter:",
            placeholder="Speak a topic or question using Wispr Flow...",
            key=topic_input_key,
            on_change=_on_topic_enter,
        )

        # Automatically focus the topic input.
        _focus_topic_input(st.session_state.tl_nonce)

        # Automatically submit after 5 seconds of inactivity.
        _topic_auto_submit_timer(idle_seconds=5)

        if st.button(
            "Explain Topic ➤",
            type="primary",
            use_container_width=True,
            key="tl_submit_btn",
        ):
            candidate_val = (typed_topic or "").strip()

            if candidate_val:
                st.session_state.tl_pending_topic = candidate_val
                st.session_state[topic_input_key] = ""
                st.rerun()


    if st.session_state.tl_pending_topic:
        topic_to_explain = st.session_state.tl_pending_topic
        st.session_state.tl_pending_topic = ""
        with st.spinner(f"Preparing a structured {st.session_state.tl_depth.lower()} explanation..."):
            explanation, audio_bytes, mime = _explain_topic(
                topic=topic_to_explain,
                depth=st.session_state.tl_depth,
                language=st.session_state.tl_language,
                prior_qa=st.session_state.tl_history,
                voice=st.session_state.get("tts_voice"),
            )
        st.session_state.tl_current_topic = topic_to_explain
        st.session_state.tl_current_explanation = explanation
        st.session_state.tl_audio = audio_bytes
        st.session_state.tl_audio_mime = mime
        st.session_state.tl_nonce += 1

        first_line = next(
            (line.strip("* ") for line in explanation.splitlines() if line.strip() and not line.strip().startswith("#")),
            topic_to_explain,
        )
        st.session_state.tl_history.append(
            {
                "topic": topic_to_explain,
                "depth": st.session_state.tl_depth,
                "explanation": explanation,
                "summary_line": first_line[:140],
            }
        )
        st.rerun()

    with right_col:
        st.markdown('<div class="mi-card">', unsafe_allow_html=True)
        if not st.session_state.tl_current_explanation:
            st.markdown("### Tutor Explanation Stage")
            st.info(
                "The cursor is ready in the input box on the left. Dictate or pick a topic to get a structured breakdown with "
                "**Big Picture**, **Everyday Analogy**, **Key Pointers**, and a **Quick Check**."
            )
        else:
            safe_topic = html.escape(st.session_state.tl_current_topic)
            st.caption(f"Topic • {st.session_state.tl_depth} • {st.session_state.tl_language}")
            st.markdown(f'<div class="question-bubble">“{safe_topic}”</div>', unsafe_allow_html=True)

            if st.session_state.tl_audio:
                st.audio(
                    st.session_state.tl_audio,
                    format=st.session_state.tl_audio_mime,
                    autoplay=True,
                )

            st.markdown(st.session_state.tl_current_explanation)
        st.markdown("</div>", unsafe_allow_html=True)

    if len(st.session_state.tl_history) > 1:
        with st.expander("📖 Previous Topics Explained in This Session", expanded=False):
            for idx, item in enumerate(reversed(st.session_state.tl_history[:-1]), start=1):
                st.markdown(f"**{idx}. {item['topic']}** _({item['depth']})_")
                st.markdown(item["explanation"])
                st.divider()