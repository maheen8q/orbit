<div align="center">

# ◎ Orbit

**A personal agent that opens with your laptop and tells you what to do next.**

![Python](https://img.shields.io/badge/Python-11111b?style=flat-square&logo=python&logoColor=cba6f7)
![LangGraph](https://img.shields.io/badge/LangGraph-11111b?style=flat-square&logo=langgraph&logoColor=cba6f7)
![Gemini](https://img.shields.io/badge/Gemini-11111b?style=flat-square&logo=googlegemini&logoColor=cba6f7)
![Windows](https://img.shields.io/badge/Windows-11111b?style=flat-square&logoColor=cba6f7)

</div>

---

### ✦ What it does

| | |
|---|---|
| **Focus** | Names one thing to do right now |
| **Plan** | Turns long-term goals into three daily tasks |
| **Remember** | Rewrites its own notes as you chat |
| **Observe** | Reads recent commits from your projects |
| **Recover** | Falls back to a second model route if the first fails |

---

### ✦ The graph

A tool-calling agent built as a LangGraph state machine. The state is the message list. The model decides whether it needs a tool, reads the result, then answers.

```mermaid
flowchart LR
    S((start)) --> T[think]
    T -- needs a tool --> U[tools]
    U -- result --> T
    T -- done --> E((end))
    U -.- C[recent_commits]
    U -.- K[current_time]
    U -.- G[read_goals]
```

---

### ✦ Architecture

```mermaid
flowchart TD
    A[Chat window] --> O[orbit.py]
    D[Daily goals window] --> O
    W[Task Scheduler] --> A
    W --> D
    O --> L[LangGraph agent]
    L --> M[Gemini API]
    O -. fallback .-> F[Antigravity CLI]
    O <--> N[(Markdown notes)]
```

---

### ✦ Stack

| Layer | Technology |
|---|---|
| Agent orchestration | LangGraph (`StateGraph`, `ToolNode`, `tools_condition`) |
| Model integration | LangChain, `langchain-google-genai` |
| Model | Gemini 3.5 Flash-Lite |
| Fallback | Antigravity CLI (`agy`) |
| Backend | Python `http.server`, local only |
| Chat UI | HTML, CSS, vanilla JavaScript in an app window |
| Daily window | Tkinter |
| Memory | Plain Markdown files |
| Automation | Windows Task Scheduler |
| Tooling | uv, Git |

---

### ✦ Quick start

Needs Windows, Python, Git, [uv](https://docs.astral.sh/uv/), Antigravity CLI (signed in) and a [Gemini API key](https://aistudio.google.com/apikey).

```powershell
git clone https://github.com/maheen8q/orbit.git $HOME\orbit
cd $HOME\orbit
uv venv
uv pip install -r requirements.txt
Set-Content api_key.txt "your-key" -Encoding ascii

python orbit_app.py --install          # open on sign-in and unlock
python orbit_daily.py --install 09:00  # daily goals window
```

Add your goals with the **Goals** button. To track more projects, list their folders in `projects.txt`.

---

### ✦ Structure

```
orbit/
├── agent.py         graph and tools
├── orbit.py         prompt, memory, fallback
├── orbit_app.py     local server and chat UI
├── orbit_daily.py   daily goals window
└── requirements.txt
```

---

### ✦ Privacy

Your key, goals and notes are git-ignored. Goals, notes and commit messages are sent to Google's models, so keep secrets out of them.

### ✦ Next

- [ ] GitHub issue tool that suggests reproduction steps
- [ ] Human approval before goals change
- [ ] Daily goals inside the chat window
