# VoiceLearn AI — Conversational Mock Interviewer

An interactive, voice-first mock interview app where the AI asks a question, you answer with **Wispr Flow** (or typing), and the conversation continues dynamically with follow-up probes, scoring, and optional speech playback via **Edge TTS** (with **pyttsx3** local fallback).

## Run locally (Windows)

From the `Wispr-Flow-Hackathon` directory, set `GROQ_API_KEY` in the ignored
`.env` file. Do not commit the key. In this workspace, the existing virtual
environment is one directory above the repository:

```powershell
..\.venv\Scripts\python.exe -m streamlit run app.py
```

For a fresh checkout, create an environment in the repository and install the
dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Mock interview

Choose manual setup or the guided voice setup. Experience can be entered in
months or fractional years and is normalized to years. The guided flow asks
for role-aware details one at a time, accepts natural corrections, then checks
the profile and readiness conversationally. Use Wispr Flow to dictate setup
answers and interview responses. The answer box auto-submits after five seconds
without new text, with a **Submit now** button as a fallback. Choose a supported
interviewer voice from the sidebar; speech playback normalizes common technical
abbreviations and falls back to available local/browser speech where possible.

Interview text is saved locally in SQLite with UTC timestamps. Open **History**
to review question-led transcripts with India Standard Time timestamps or delete
a session. No raw audio is recorded or stored.

Run the focused tests from the repository directory:

```powershell
..\.venv\Scripts\python.exe -m unittest discover -v
node tests/test_voice_component.js
```
