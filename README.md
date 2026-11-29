# 🎙️ VoiceLearn AI

**VoiceLearn AI** is a voice-first learning, mock interview, and career storytelling coach built for the **Wispr Flow Hackathon**. Designed around natural voice dictation, it helps learners, students, and job seekers practice speaking technical concepts aloud, complete adaptive mock interviews, and structure real project experience into interview-ready stories.

**Live Demo:** [https://wispr-flow-hackathon-erpzzuajajgocwntkrgowh.streamlit.app/](https://wispr-flow-hackathon-erpzzuajajgocwntkrgowh.streamlit.app/)

## ✨ Key Features

* **📚 Voice-Based Topic Learning:** Dictate any technical concept or question using **Wispr Flow** (in English, Hindi, or Hinglish) and receive a structured four-part breakdown (*Big Picture*, *Everyday Analogy*, *Key Pointers*, and a *Quick Check*) paired with text-to-speech playback.
* **🎯 Adaptive Mock Interviews:** Practice role-specific technical and behavioral interviews with real-time answer scoring, dynamic follow-up probing, and actionable sample improvements.
* **🚀 Career Story Coach (STAR Framework):** Speak rough notes about your projects, internships, or work history and turn them into concise, high-impact interview answers structured around **STAR**:
  * **S — Situation:** Brief context of the project, team, or challenge.
  * **T — Task:** Your specific goal or responsibility.
  * **A — Action:** Concrete steps, tools, and architectural decisions you drove.
  * **R — Result:** Measurable outcomes, impact, and key takeaways.
* **🛡️ Key-Safe & Resilient Architecture:** Separates voice capture, orchestration, inference, and storage. Starts cleanly without a `.env` file or secret API keys, showing helpful fallback guidance when external LLM/TTS keys are not configured.

## 🐳 Quick Start with Docker (Recommended)

You can build and launch **VoiceLearn AI** with a single command—no `.env` file or API keys required to start the UI.

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Venkatesh0610/Wispr-Flow-Hackathon.git
   cd Wispr-Flow-Hackathon
   ```

2. **Start the application:**
   ```bash
   docker compose up --build -d
   ```

3. **Open in your browser:**
   Navigate to **[http://localhost:8501](http://localhost:8501)**

4. **Stop the container when finished:**
   ```bash
   docker compose down
   ```

## ⚙️ Optional Environment Configuration

To enable live LLM responses (powered by **Groq AI** by default) and voice synthesis, copy `.env.example` to `.env` and add your API key(s):

```bash
cp .env.example .env
```

```env
GROQ_API_KEY=your_groq_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
GOOGLE_API_KEY=your_google_api_key_here
```

> **Note:** Never commit your `.env` file or local `.db` files. If no API keys are provided, the application still launches its full interface and falls back gracefully with a clear `"API key not set"` notice when live AI generation is triggered.

## 💻 Local Development Setup (Without Docker)

1. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # Windows (PowerShell)
   venv\Scripts\Activate.ps1
   # macOS / Linux
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Streamlit app:**
   ```bash
   streamlit run app.py
   ```

4. **Run the test suite:**
   ```bash
   pytest
   ```

## 🏗️ Architecture & Tech Stack

| Layer | Technology | Role & Fallback Resilience |
| :--- | :--- | :--- |
| **Voice Input** | **Wispr Flow + Custom Component** | OS-level voice-to-text dictation into auto-focused fields, backed by `components/voice_input/index.html` and standard keyboard typing. |
| **Frontend UI** | **Streamlit** | Modular workspace (`app.py`, `home_page.py`, `topic_learning.py`, `career_story_coach.py`, `interview_profile.py`, `interview_history.py`, `report_ui.py`). |
| **API & Orchestration** | **LangGraph + FastAPI** | `agent/graph.py` & `agent/state.py` manage multi-turn tutoring, interview follow-ups, and STAR story workflows alongside `api/main.py`. |
| **LLM Inference** | **Groq AI** | Fast default LLM inference (`llm/model.py`), decoupled so alternative APIs or local models (e.g., Ollama) can be swapped in without UI changes. |
| **Voice Output & Storage** | **TTS + SQLite + Docker** | Non-blocking speech synthesis (`voice/tts.py`), SQLite persistence (`database/`), and reproducible Docker deployment on port `8501`. |

## 📁 Project Structure

```text
Wispr-Flow-Hackathon/
├── app.py                        # Main Streamlit application entrypoint
├── home_page.py                  # Landing page & workflow overview
├── topic_learning.py             # Voice-based Topic Learning module
├── career_story_coach.py         # STAR-framework Career Story Coach
├── interview_profile.py          # Candidate role & interview setup
├── interview_history.py          # Past session & attempt history view
├── report_ui.py                  # Post-interview scorecard & feedback UI
├── agent/
│   ├── graph.py                  # LangGraph state machine & interview flow
│   └── state.py                  # Shared conversation & evaluation state
├── api/
│   └── main.py                   # API endpoints for session & history access
├── components/
│   └── voice_input/
│       └── index.html            # Custom browser voice input component
├── config/
│   └── settings.py               # Environment & app configuration
├── database/
│   ├── db.py                     # SQLite connection setup
│   ├── models.py                 # Database schema & ORM models
│   └── repository.py             # Data access & session persistence
├── llm/
│   └── model.py                  # Groq LLM wrapper & key-safe fallbacks
├── voice/
│   └── tts.py                    # Text-to-speech synthesis helper
├── tests/                        # Unit & UI tests (pytest & JS component tests)
├── Dockerfile                    # Container build instructions
├── docker-compose.yml            # One-command startup on port 8501
├── .env.example                  # Template for optional API keys
└── requirements.txt              # Python dependencies
```

## 📄 License

This project was built for the **Wispr Flow Hackathon** and is open-source for educational and evaluation purposes.