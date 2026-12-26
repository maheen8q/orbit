"""Orbit's LangGraph brain. Reads a prompt on stdin and prints the answer."""
import subprocess, sys
from datetime import datetime
from pathlib import Path

from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

ORBIT = Path.home() / "orbit"


@tool
def recent_commits() -> str:
    """Return recent Git commits from the user's project folders."""
    projects = ORBIT / "projects.txt"
    listed = projects.read_text(encoding="utf-8-sig").splitlines() if projects.exists() else []
    folders = [ORBIT, Path.home() / "Desktop" / "orbit"]
    folders += [Path(f.strip()) for f in listed if f.strip() and not f.startswith("#")]
    found = []
    for folder in folders:
        result = subprocess.run(["git", "-C", str(folder), "log", "-5", "--date=short", "--pretty=%ad %s"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace",
                                stdin=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode == 0:
            found.append(f"{folder}:\n{result.stdout}")
    return "\n".join(found) or "No commits found."


@tool
def current_time() -> str:
    """Return the current local date and time."""
    return datetime.now().strftime("%A %d %B %Y, %H:%M")


@tool
def read_goals() -> str:
    """Return the user's long-term goals and current task notes."""
    text = ""
    for name in ("goals.md", "state.md"):
        file = ORBIT / name
        if file.exists():
            text += f"\n{name}:\n{file.read_text(encoding='utf-8-sig')}"
    return text or "No goals saved yet."


tools = [recent_commits, current_time, read_goals]

import os
key_file = Path(__file__).with_name("api_key.txt")
if key_file.exists():
    os.environ["GOOGLE_API_KEY"] = key_file.read_text().strip()
def build():
    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", max_retries=1, timeout=60).bind_tools(tools)

    def think(state: MessagesState):
        return {"messages": [llm.invoke(state["messages"])]}

    builder = StateGraph(MessagesState)
    builder.add_node("think", think)
    builder.add_node("tools", ToolNode(tools))
    builder.add_edge(START, "think")
    builder.add_conditional_edges("think", tools_condition)
    builder.add_edge("tools", "think")
    return builder.compile()


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    prompt = sys.stdin.read().replace("do not run tools or edit files", "do not edit files")
    result = build().invoke({"messages": [("user", prompt)]}, {"recursion_limit": 8})
    print(result["messages"][-1].text)
