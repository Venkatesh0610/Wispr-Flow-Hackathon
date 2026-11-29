import re
import textwrap
import streamlit as st


def _html(markup: str) -> str:
    dedented = textwrap.dedent(markup).strip()
    # Remove indentation on every line so Markdown never sees 4+ leading spaces
    return "\n".join(line.lstrip() for line in dedented.splitlines())


HERO_SAMPLE_HTML = _html(
"""
<div style="background:linear-gradient(135deg,#0B1220 0%,#172554 55%,#312E81 100%);color:#FFFFFF;border-radius:16px;padding:18px;border:1px solid rgba(148,163,184,0.25);">
<div style="font-size:0.74rem;font-weight:800;letter-spacing:1.2px;color:#93C5FD;margin-bottom:10px;">
SAMPLE VISUAL PREVIEW • WISPR FLOW + AI
</div>
<div style="background:rgba(255,255,255,0.06);border:1px solid rgba(148,163,184,0.2);border-radius:12px;padding:10px;text-align:center;">
<svg viewBox="0 0 520 220" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="VoiceLearn AI voice-to-AI coaching workflow">
<defs>
<linearGradient id="vlCardGrad" x1="0" y1="0" x2="1" y2="1">
<stop offset="0%" stop-color="#1E293B" stop-opacity="0.95"/>
<stop offset="100%" stop-color="#1E1B4B" stop-opacity="0.95"/>
</linearGradient>
<linearGradient id="vlAccentGrad" x1="0" y1="0" x2="1" y2="0">
<stop offset="0%" stop-color="#38BDF8"/>
<stop offset="100%" stop-color="#A5B4FC"/>
</linearGradient>
</defs>

<rect x="16" y="24" width="155" height="172" rx="14" fill="url(#vlCardGrad)" stroke="#60A5FA" stroke-width="1.5"/>
<circle cx="93" cy="62" r="20" fill="#1D4ED8" fill-opacity="0.45" stroke="#93C5FD" stroke-width="1.5"/>
<text x="93" y="68" text-anchor="middle" font-size="18">🎙️</text>
<text x="93" y="102" text-anchor="middle" fill="#FFFFFF" font-size="13" font-weight="700" font-family="system-ui, sans-serif">Wispr Flow Voice</text>
<text x="93" y="120" text-anchor="middle" fill="#CBD5E1" font-size="10.5" font-family="system-ui, sans-serif">Speak naturally &amp; dictate</text>

<rect x="47" y="144" width="6" height="16" rx="3" fill="#38BDF8"/>
<rect x="60" y="135" width="6" height="34" rx="3" fill="#60A5FA"/>
<rect x="73" y="128" width="6" height="48" rx="3" fill="#A5B4FC"/>
<rect x="86" y="138" width="6" height="28" rx="3" fill="#38BDF8"/>
<rect x="99" y="131" width="6" height="42" rx="3" fill="#60A5FA"/>
<rect x="112" y="141" width="6" height="22" rx="3" fill="#A5B4FC"/>
<rect x="125" y="146" width="6" height="12" rx="3" fill="#38BDF8"/>

<line x1="176" y1="110" x2="214" y2="110" stroke="url(#vlAccentGrad)" stroke-width="2.5" stroke-dasharray="4,3"/>
<polygon points="214,105 224,110 214,115" fill="#93C5FD"/>

<rect x="228" y="42" width="132" height="136" rx="14" fill="url(#vlCardGrad)" stroke="#818CF8" stroke-width="1.5"/>
<circle cx="294" cy="78" r="20" fill="#4338CA" fill-opacity="0.5" stroke="#C7D2FE" stroke-width="1.5"/>
<text x="294" y="84" text-anchor="middle" font-size="18">🧠</text>
<text x="294" y="116" text-anchor="middle" fill="#FFFFFF" font-size="12.5" font-weight="700" font-family="system-ui, sans-serif">VoiceLearn AI</text>
<text x="294" y="134" text-anchor="middle" fill="#C7D2FE" font-size="10" font-family="system-ui, sans-serif">LangGraph • Speech</text>
<text x="294" y="149" text-anchor="middle" fill="#94A3B8" font-size="9.5" font-family="system-ui, sans-serif">Real-time coaching</text>

<line x1="365" y1="110" x2="394" y2="110" stroke="url(#vlAccentGrad)" stroke-width="2.5" stroke-dasharray="4,3"/>
<polygon points="394,105 404,110 394,115" fill="#93C5FD"/>

<rect x="408" y="24" width="96" height="50" rx="10" fill="#0F172A" stroke="#34D399" stroke-width="1.2"/>
<text x="456" y="45" text-anchor="middle" fill="#A7F3D0" font-size="10.5" font-weight="700" font-family="system-ui, sans-serif">📘 Topic Tutor</text>
<text x="456" y="61" text-anchor="middle" fill="#CBD5E1" font-size="9" font-family="system-ui, sans-serif">Analogies &amp; checks</text>

<rect x="408" y="85" width="96" height="50" rx="10" fill="#0F172A" stroke="#60A5FA" stroke-width="1.2"/>
<text x="456" y="106" text-anchor="middle" fill="#BFDBFE" font-size="10.5" font-weight="700" font-family="system-ui, sans-serif">🎙️ Interviews</text>
<text x="456" y="122" text-anchor="middle" fill="#CBD5E1" font-size="9" font-family="system-ui, sans-serif">Voice &amp; follow-ups</text>

<rect x="408" y="146" width="96" height="50" rx="10" fill="#0F172A" stroke="#F472B6" stroke-width="1.2"/>
<text x="456" y="167" text-anchor="middle" fill="#FBCFE8" font-size="10.5" font-weight="700" font-family="system-ui, sans-serif">🚀 Story Coach</text>
<text x="456" y="183" text-anchor="middle" fill="#CBD5E1" font-size="9" font-family="system-ui, sans-serif">STAR framing</text>
</svg>
</div>
<div style="font-size:0.78rem;color:#CBD5E1;margin-top:8px;text-align:center;">
Dictate questions or answers with Wispr Flow for guided learning, mock interviews, and career stories.
</div>
</div>
"""
)


@st.dialog("Explore VoiceLearn AI", width="large")
def show_feature_dialog():
    feature_key = st.session_state.get("selected_home_feature")

    feature_details = {
        "Mock Interviews": {
            "icon": "🎙️",
            "subtitle": "Build confidence through realistic AI interviews.",
            "description": (
                "Practise role-based technical and behavioural interviews "
                "with an AI interviewer that asks relevant questions and "
                "dynamic follow-ups based on your responses."
            ),
            "capabilities": [
                "AI-generated interview questions based on your target role",
                "Voice-based answer input using Wispr Flow",
                "Automatic answer evaluation and scoring",
                "Improved interview-ready answers and actionable feedback",
                "Dynamic follow-up questions",
                "Interview performance insights",
            ],
            "tagline": "Practise confidently. Perform better.",
        },
        "Topic Learning": {
            "icon": "📘",
            "subtitle": "Understand difficult concepts in a simpler way.",
            "description": (
                "Learn technical topics through conversational AI "
                "explanations, practical examples, relatable analogies, "
                "and interactive knowledge checks."
            ),
            "capabilities": [
                "Voice-based topic requests using Wispr Flow",
                "Beginner-friendly technical explanations",
                "Real-world examples and analogies",
                "Interactive quizzes and knowledge checks",
                "Personalized explanations based on your understanding",
                "Text-to-speech learning experience",
            ],
            "tagline": "Learn at your pace. Master every concept.",
        },
        "Career Story Coach": {
            "icon": "🚀",
            "subtitle": "Turn your experience into compelling interview stories.",
            "description": (
                "Build a structured career profile using your projects, "
                "technical skills, and work experience. Practise explaining "
                "your real contributions with AI-powered guidance."
            ),
            "capabilities": [
                "Voice-first candidate profile setup",
                "Project explanation practice",
                "Work experience storytelling using STAR",
                "Technical skill revision",
                "AI evaluation and improved answer framing",
                "Personalized follow-up questions",
            ],
            "tagline": "Own your experience. Tell your story.",
        },
    }

    details = feature_details.get(feature_key)

    if not details:
        st.info("Select a feature to explore.")
        return

    st.markdown(
        _html(
            f"""
            <div class="feature-popup-content">
                <div class="feature-popup-icon">{details["icon"]}</div>
                <div class="feature-popup-subtitle">
                    {details["subtitle"]}
                </div>
                <div class="feature-popup-description">
                    {details["description"]}
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    st.markdown("#### What you can do")

    for capability in details["capabilities"]:
        st.markdown(f"- {capability}")

    st.markdown(
        _html(
            f"""
            <div class="feature-popup-tagline">
                ✦ {details["tagline"]}
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    if st.button(
        "Explore This Feature →",
        type="primary",
        use_container_width=True,
        key="feature_popup_explore",
    ):
        destinations = {
            "Mock Interviews": "Mock Interview",
            "Topic Learning": "Topic Learning",
            "Career Story Coach": "Career Story Coach",
        }

        st.session_state["selected_home_feature"] = None
        st.session_state["home_feature_navigation"] = destinations[feature_key]
        st.rerun()


def render_home_page(on_navigate):
    st.markdown(
        _html(
            """
            <style>
            .vl-pill-badge {
                display: inline-block;
                background: #EEF2FF;
                color: #4338CA;
                border: 1px solid #C7D2FE;
                padding: 6px 13px;
                border-radius: 30px;
                font-size: 0.78rem;
                font-weight: 750;
                margin-bottom: 14px;
            }

            .vl-hero-title {
                font-size: clamp(2.3rem, 4vw, 3.4rem);
                font-weight: 850;
                line-height: 1.08;
                letter-spacing: -1.5px;
                color: #111827;
                margin-bottom: 12px;
            }

            .vl-hero-pillars {
                color: #4F46E5;
                font-size: 1.05rem;
                font-weight: 750;
                margin-bottom: 13px;
            }

            .vl-hero-sub {
                color: #64748B;
                font-size: 0.98rem;
                line-height: 1.7;
                max-width: 570px;
                margin-bottom: 20px;
            }

            .vl-section-heading {
                font-size: 1.35rem;
                font-weight: 800;
                color: #0F172A;
                margin-bottom: 3px;
            }

            .vl-section-subtitle {
                font-size: 0.85rem;
                color: #64748B;
                margin-bottom: 18px;
            }

            .vl-feature-card {
                min-height: 190px;
                height: 100%;
                padding: 17px;
                border-radius: 15px;
                border: 1px solid #E2E8F0;
                margin-bottom: 10px;
                transition: transform 0.2s ease, box-shadow 0.2s ease;
            }

            .vl-feature-card:hover {
                transform: translateY(-3px);
                box-shadow: 0 8px 20px rgba(15,23,42,0.08);
            }

            .vl-feature-icon {
                font-size: 1.8rem;
                margin-bottom: 12px;
            }

            .vl-feature-title {
                font-size: 0.96rem;
                font-weight: 800;
                color: #0F172A;
                margin-bottom: 7px;
            }

            .vl-feature-desc {
                color: #475569;
                font-size: 0.79rem;
                line-height: 1.55;
                margin-bottom: 13px;
            }

            .vl-feature-tag {
                display: inline-block;
                padding: 4px 9px;
                border-radius: 20px;
                background: rgba(255,255,255,0.75);
                border: 1px solid rgba(148,163,184,0.35);
                color: #334155;
                font-size: 0.68rem;
                font-weight: 750;
            }

            .vl-stack-item {
                text-align: center;
                padding: 14px 8px;
                border-radius: 13px;
                background: #F8FAFC;
                border: 1px solid #E2E8F0;
                margin-bottom: 10px;
                min-height: 85px;
            }

            .vl-stack-icon {
                font-size: 1.5rem;
                margin-bottom: 5px;
            }

            .vl-stack-label {
                color: #1E293B;
                font-weight: 750;
                font-size: 0.8rem;
            }

            div.stButton > button {
                border-radius: 10px;
                font-weight: 700;
                min-height: 38px;
                padding: 0.35rem 0.75rem;
                font-size: 0.86rem;
            }

            .vl-footer-wrapper {
                background: linear-gradient(135deg, #0B1220, #172554, #312E81);
                border: 1px solid rgba(148,163,184,0.25);
                border-radius: 18px;
                padding: 24px 28px 16px 28px;
                margin-top: 22px;
                color: white;
            }

            .vl-footer-label {
                color: #93C5FD;
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 2px;
                margin-bottom: 10px;
            }

            .vl-footer-title {
                color: white;
                font-size: 22px;
                font-weight: 850;
                line-height: 1.35;
            }

            .vl-footer-description {
                color: #CBD5E1;
                font-size: 13px;
                line-height: 1.65;
                margin-top: 6px;
            }

            .vl-footer-divider {
                height: 1px;
                background: rgba(255,255,255,0.16);
                margin: 18px 0 12px 0;
            }

            .vl-footer-copy {
                color: #CBD5E1;
                font-size: 11px;
            }

            div[data-testid="stLinkButton"] a {
                border-radius: 9px !important;
                font-weight: 700 !important;
                min-height: 38px !important;
            }

            .feature-popup-content {
                animation: featurePopupEnter 0.45s ease both;
                padding: 8px 0 15px;
            }

            .feature-popup-icon {
                width: 65px;
                height: 65px;
                display: flex;
                align-items: center;
                justify-content: center;
                background: linear-gradient(135deg,#EEF2FF,#DBEAFE);
                border-radius: 18px;
                font-size: 32px;
                margin-bottom: 15px;
            }

            .feature-popup-subtitle {
                color: #4338CA;
                font-size: 18px;
                font-weight: 800;
                margin-bottom: 10px;
            }

            .feature-popup-description {
                color: #475569;
                font-size: 14px;
                line-height: 1.8;
            }

            .feature-popup-tagline {
                margin-top: 20px;
                padding: 15px;
                background: linear-gradient(120deg,#EEF2FF,#F5F3FF);
                border: 1px solid #C7D2FE;
                border-radius: 12px;
                color: #3730A3;
                font-size: 14px;
                font-weight: 800;
                text-align: center;
            }

            @keyframes featurePopupEnter {
                from {
                    opacity: 0;
                    transform: translateY(18px) scale(.97);
                }
                to {
                    opacity: 1;
                    transform: translateY(0) scale(1);
                }
            }

            @media(max-width: 768px) {
                .vl-hero-title {
                    font-size: 2.4rem;
                }

                .vl-feature-card {
                    min-height: 160px;
                }
            }
            </style>
            """
        ),
        unsafe_allow_html=True,
    )

    # -------------------------------------------------
    # HERO SECTION
    # -------------------------------------------------
    with st.container(border=True):
        hero_left, hero_right = st.columns([1.05, 1.0], gap="large")

        with hero_left:
            st.markdown(
                _html(
                    """
                    <div style="font-size:12px;font-weight:800;color:#64748B;
                    letter-spacing:1px;margin:10px 0 9px;">EXPLORE YOUR LEARNING SPACE</div>
                    """
                ),
                unsafe_allow_html=True,
            )

            nav_col1, nav_col2, nav_col3 = st.columns(3, gap="small")

            with nav_col1:
                if st.button(
                    "📘 Start Learning",
                    type="primary",
                    use_container_width=True,
                    key="hero_start_btn",
                ):
                    on_navigate("Topic Learning")

            with nav_col2:
                if st.button(
                    "🎙️ Mock Interview",
                    use_container_width=True,
                    key="hero_interview_btn",
                ):
                    on_navigate("Mock Interview")

            with nav_col3:
                if st.button(
                    "🚀 Career Coach",
                    use_container_width=True,
                    key="home_career_story_coach",
                ):
                    on_navigate("Career Story Coach")

            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

            if st.button(
                "▶ Watch Product Walkthrough",
                use_container_width=True,
                key="hero_demo_btn",
            ):
                st.session_state["show_demo_guide"] = not st.session_state.get(
                    "show_demo_guide", False
                )
                st.rerun()

        with hero_right:
            st.markdown(
                HERO_SAMPLE_HTML,
                unsafe_allow_html=True,
            )

    # -------------------------------------------------
    # DEMO GUIDE
    # -------------------------------------------------
    if st.session_state.get("show_demo_guide", False):
        with st.container(border=True):
            st.markdown("### 🎬 Quick Walkthrough")
            st.markdown(
                """
                **1. Topic Learning**

                Open Topic Learning, activate Wispr Flow, and speak a
                question such as *"Explain RAG in simple words"*.

                **2. Mock Interview**

                Start a role-based interview, dictate your answers using
                Wispr Flow, and review your performance report.

                **3. Career Story Coach**

                Structure your projects and experience with AI guidance
                and voice dictation.
                """
            )

    # -------------------------------------------------
    # KEY FEATURES - INFORMATIONAL ONLY
    # -------------------------------------------------
    st.markdown("")

    with st.container(border=True):
        st.markdown(
            _html(
                """
                <div class="vl-section-heading">Explore VoiceLearn AI</div>
                <div class="vl-section-subtitle">
                    Everything you need to learn, practice, and improve with AI.
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

        feature_data = [
            {
                "icon": "🎙️",
                "title": "Mock Interviews",
                "desc": "Practise realistic interviews with AI-generated questions, voice-based answers, and personalized feedback.",
                "bg": "#F3E8FF",
                "tag": "VOICE-BASED PRACTICE",
            },
            {
                "icon": "📘",
                "title": "Topic Learning",
                "desc": "Understand technical concepts with simple explanations, practical examples, and interactive quizzes.",
                "bg": "#DBEAFE",
                "tag": "PERSONALIZED LEARNING",
            },
            {
                "icon": "🚀",
                "title": "Career Story Coach",
                "desc": "Transform your projects, skills, and work experience into confident, interview-ready stories.",
                "bg": "#D1FAE5",
                "tag": "CAREER DEVELOPMENT",
            },
        ]

        feature_cols = st.columns(3, gap="medium")

        for col, item in zip(feature_cols, feature_data):
            with col:
                st.markdown(
                    _html(
                        f"""
                        <div class="vl-feature-card" style="background:{item['bg']};">
                            <div class="vl-feature-icon">{item['icon']}</div>
                            <div class="vl-feature-title">{item['title']}</div>
                            <div class="vl-feature-desc">{item['desc']}</div>
                            <span class="vl-feature-tag">{item['tag']}</span>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

                if st.button(
                    "Explore Feature →",
                    key=f"explore_{item['title'].replace(' ', '_')}",
                    use_container_width=True,
                ):
                    st.session_state["selected_home_feature"] = item["title"]
                    st.rerun()

    # -------------------------------------------------
    # TECH STACK
    # -------------------------------------------------
    st.markdown("")

    with st.container(border=True):
        st.markdown(
            _html(
                """
                <div class="vl-section-heading">⚙️ Tech Stack</div>
                <div class="vl-section-subtitle">
                    Built with modern and powerful technologies.
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

        stack_items = [
            ("🐍", "Python"),
            ("🎈", "Streamlit"),
            ("🕸️", "LangGraph"),
            ("⚡", "FastAPI"),
            ("🚀", "Groq"),
            ("🦙", "Ollama"),
            ("🗄️", "SQLite"),
            ("🎙️", "Wispr Flow"),
        ]

        stack_cols = st.columns(4)

        for idx, (icon, label) in enumerate(stack_items):
            with stack_cols[idx % 4]:
                st.markdown(
                    _html(
                        f"""
                        <div class="vl-stack-item">
                            <div class="vl-stack-icon">{icon}</div>
                            <div class="vl-stack-label">{label}</div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

    with st.container(border=True):
        st.markdown("### About Us · Team SUDO")
        st.caption("Meet the team behind VoiceLearn AI.")
        member_one, member_two = st.columns(2, gap="large")
        with member_one:
            st.markdown("**A Venkatesh**")
            st.caption("AI & Voice Architecture")
        with member_two:
            st.markdown("**Deeksha**")
            st.caption("Experience & Learning Flow")

    # FOOTER
    # -------------------------------------------------
    st.markdown(
        _html(
            """
            <div class="vl-footer-wrapper">
                <div class="vl-footer-label">VOICELEARN AI • PROJECT SHOWCASE</div>
                <div class="vl-footer-title">Learn Smarter. Grow Faster.</div>
                <div class="vl-footer-description">
                    Your AI-powered learning companion for smarter learning,
                    confident interviews and continuous improvement.
                </div>
                <div class="vl-footer-divider"></div>
                <div class="vl-footer-copy">
                    © 2026 VoiceLearn AI
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    st.markdown("")

    link1, link2, link3 = st.columns(3, gap="medium")

    with link1:
        st.link_button(
            "💻 GitHub",
            "https://github.com/Venkatesh0610/Wispr-Flow-Hackathon",
            use_container_width=True,
        )

    with link2:
        st.link_button(
            "▶ YouTube",
            "https://www.youtube.com/@avenkatesh0610",
            use_container_width=True,
        )

    with link3:
        st.link_button(
            "🔗 LinkedIn",
            "https://www.linkedin.com/in/venkatesh-a-400459191/",
            use_container_width=True,
        )

    # FEATURE DETAIL POPUP
    if st.session_state.get("selected_home_feature"):
        show_feature_dialog()

    # HANDLE NAVIGATION FROM FEATURE POPUP
    destination = st.session_state.pop("home_feature_navigation", None)

    if destination:
        on_navigate(destination)