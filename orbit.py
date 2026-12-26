"""Orbit: opens when you unlock your laptop, tells you what to do now, and keeps its own notes.

  python orbit.py --install   (once, to start it automatically)
  python orbit.py             (run it now)
"""
import os, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

HOME = Path.home() / "orbit"
MARK = "===STATE==="

RULES = f"""You are Orbit, my personal assistant. Answer from the text below only; do not run tools or edit files.
Be brief, plain and warm. Name ONE thing to do right now, small enough to start in 5 minutes,
then at most two things for later. Use the time of day and allow for rest and university work.
Never mark something done unless I said so or a commit clearly shows it.
If I am stuck or behind, make the next step smaller instead of piling up work.
After your reply, write a line containing only {MARK} and then your full updated notes:
open tasks, finished tasks with dates, blockers. Keep them under 60 lines."""


def read(name, default=""):
    path = HOME / name
    return path.read_text(encoding="utf-8-sig") if path.exists() else default


def git(folder, *args):
    try:
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=30, env=env,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None


def commits():
    found = []
    for line in read("projects.txt").splitlines():
        folder = line.strip()
        if folder and not folder.startswith("#"):
            result = git(folder, "log", "--since=3 days ago", "-n", "10",
                         "--date=short", "--pretty=%ad %s")
            if result and result.returncode == 0 and result.stdout.strip():
                found.append(f"{Path(folder).name}:\n{result.stdout.strip()}")
    return "\n".join(found) or "none seen"


def run_agent(prompt):
    """Try the LangGraph agent. Return None if it can't answer, so agy takes over."""
    folder = HOME
    python, script = folder / ".venv" / "Scripts" / "python.exe", folder / "agent.py"
    if not (python.exists() and script.exists()):
        return None
    try:
        result = subprocess.run([str(python), str(script)], input=prompt, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=90, cwd=folder)
    except (OSError, subprocess.TimeoutExpired) as problem:
        result, message = None, str(problem)
    else:
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
        message = result.stderr
    (folder / "last_error.txt").write_text(message, encoding="utf-8")
    return None


def run_agy(prompt):
    """Return (output, error message)."""
    agy = shutil.which("agy")
    if not agy:
        return "", "I can't find 'agy'. Install Antigravity CLI and sign in first."
    try:
        result = subprocess.run([agy, "-p", prompt], capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=180, cwd=HOME, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "", "That took too long. Check your internet and try again."
    if result.returncode != 0 or not result.stdout.strip():
        return "", "No answer from agy. Run 'agy update', then 'agy' to check you're signed in.\n" + result.stderr[-500:]
    return result.stdout, None


def ask(message, chat):
    prompt = "\n\n".join([
        RULES,
        f"NOW: {datetime.now():%A %d %B %Y, %H:%M}",
        "MY GOALS:\n" + read("goals.md")[:3000],
        "YOUR NOTES:\n" + read("state.md", read("today.md"))[:6000],
        "MY RECENT COMMITS:\n" + commits()[:3000],
        "THIS CHAT SO FAR:\n" + "\n".join(chat[-8:]),
        "MY MESSAGE: " + message[:2000],
    ])
    output = run_agent(prompt)
    if output is None:
        output, error = run_agy(prompt)
        if error:
            return error
    answer, found, notes = output.partition(MARK)
    if not answer.strip():
        return "No answer came back. Try again."
    if found and notes.strip():
        if (HOME / "state.md").exists():
            shutil.copy(HOME / "state.md", HOME / "state.backup.md")
        (HOME / "state.md").write_text(notes.strip() + "\n", encoding="utf-8")
    return answer.strip()


def backup():
    """Commit Orbit's own notes and push, if the folder is a git repo."""
    if not (HOME / ".git").exists():
        return
    files = [f for f in ("projects.txt",) if (HOME / f).exists()]
    if files:
        git(HOME, "add", "--", *files)
        git(HOME, "commit", "-m", "Orbit: update notes", "--", *files)
        git(HOME, "push")


def setup_files():
    old = Path.home() / "nova"
    if old.exists() and not HOME.exists():
        try:
            old.rename(HOME)
        except OSError:
            shutil.copytree(old, HOME)
    HOME.mkdir(exist_ok=True)
    for name, text in (("projects.txt", "# One project folder per line. Orbit reads recent commits.\n"),):
        if not (HOME / name).exists():
            (HOME / name).write_text(text, encoding="utf-8")


def ask_goals():
    print("\nWhat are your long-term goals? One per line, then an empty line.")
    goals = []
    try:
        while line := input("- ").strip():
            goals.append("- " + line)
    except (EOFError, KeyboardInterrupt):
        pass
    if goals:
        (HOME / "goals.md").write_text("\n".join(goals) + "\n", encoding="utf-8")


def install():
    target = HOME / "orbit.py"
    if Path(__file__).resolve() != target.resolve():
        shutil.copy(__file__, target)
    q = lambda s: str(s).replace("'", "''")
    script = f"""$ErrorActionPreference = 'Stop'
$user = "$env:USERDOMAIN\\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute '{q(sys.executable)}' -Argument '"{q(target)}"' -WorkingDirectory '{q(HOME)}'
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$class = Get-CimClass -Namespace Root/Microsoft/Windows/TaskScheduler -ClassName MSFT_TaskSessionStateChangeTrigger
$unlock = New-CimInstance -CimClass $class -Property @{{StateChange = 8; UserId = $user}} -ClientOnly
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName 'Orbit' -Action $action -Trigger $logon, $unlock -Settings $settings -Force | Out-Null
Unregister-ScheduledTask -TaskName 'Nova' -Confirm:$false -ErrorAction SilentlyContinue
foreach ($n in 'Jarvis','Nova','Orbit') {{
    Remove-Item (Join-Path ([Environment]::GetFolderPath('Startup')) "$n.lnk") -ErrorAction SilentlyContinue
}}
"""
    if subprocess.run(["powershell", "-NoProfile", "-Command", script]).returncode == 0:
        print("Installed. Orbit will open when you sign in or unlock.")
    else:
        print("Install failed. Try again in PowerShell opened with 'Run as administrator'.")


def main():
    setup_files()
    if "--install" in sys.argv:
        return install()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if not read("goals.md").strip():
        ask_goals()
    chat, message = [], "I just opened my laptop. What should I do right now?"
    while message:
        if message.lower() == "goals":
            ask_goals()
            message = "I changed my goals. What should I do right now?"
        print("\nOrbit is thinking...")
        reply = ask(message, chat)
        print("\n" + reply)
        chat += ["Me: " + message, "Orbit: " + reply]
        try:
            message = input("\nYou (done / stuck / goals / anything, Enter to close): ").strip()
        except (EOFError, KeyboardInterrupt):
            break
    backup()


if __name__ == "__main__":
    main()

