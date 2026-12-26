"""A small window with today's goals, worked out from your long-term goals.

  python orbit_daily.py --install 09:00   (show it every day at this time, 24-hour clock)
  python orbit_daily.py                   (show it now)
"""
import json, os, re, shutil, subprocess, sys, threading
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path.home() / "orbit"))
import orbit

# Change this text to change how your goals are written.
REQUEST = ("Work out today's goals from my long-term goals and your notes. "
           "Reply with exactly 3 lines, each starting with '- '. Each line is one task in 25 to 40 words: "
           "what to do, the first step, about how long it takes, and how I know it is done. "
           "No other text before the notes.")


def todays_goals():
    today = str(date.today())
    saved = orbit.read("daily.md").splitlines()
    if saved[:1] == [today]:
        return saved[1:]
    if not orbit.read("goals.md").strip():
        return ["Add your long-term goals in the Orbit app first."]
    reply = orbit.ask(REQUEST, [])
    tasks = [line[2:].strip() for line in reply.splitlines() if re.match(r"[-*] ", line)][:3]
    if not tasks:
        return [reply]  # an error message: show it, and try again next time
    (orbit.HOME / "daily.md").write_text("\n".join([today, *tasks]), encoding="utf-8")
    return tasks


STATUSES = ["todo", "doing", "done"]
LOOK = {"todo": ("#6c7086", "\u25cb  TO DO"), "doing": ("#f9e2af", "\u25d0  DOING"), "done": ("#a6e3a1", "\u25cf  DONE")}


def load_progress():
    try:
        data = json.loads(orbit.read("progress.json"))
    except ValueError:
        return {}
    return data["tasks"] if data.get("date") == str(date.today()) else {}


def set_status(task, status):
    progress = {**load_progress(), task: status}
    data = {"date": str(date.today()), "tasks": progress}
    (orbit.HOME / "progress.json").write_text(json.dumps(data), encoding="utf-8")
    # Tell Orbit too, so the chat knows what you are working on.
    with open(orbit.HOME / "state.md", "a", encoding="utf-8") as notes:
        notes.write(f"\n- {date.today()}: marked '{task}' as {status}\n")


def show():
    import tkinter as tk
    root = tk.Tk()
    root.title("Orbit - Today")
    width = 480  # the height grows to fit the text
    root.geometry(f"+{root.winfo_screenwidth() - width - 20}+40")
    root.minsize(width, 200)
    root.configure(bg="#11111b")
    root.attributes("-topmost", True)

    def label(parent, text, color="#cdd6f4", size=11, weight="normal", bg="#11111b"):
        return tk.Label(parent, text=text, fg=color, bg=bg, font=("Segoe UI", size, weight),
                        wraplength=400, justify="left", anchor="w")

    tk.Frame(root, bg="#cba6f7", height=3).pack(fill="x")
    label(root, "O R B I T", "#89dceb", 9, "bold").pack(fill="x", padx=20, pady=(14, 0))
    label(root, "Today's goals", "#e6e9ff", 18, "bold").pack(fill="x", padx=20)
    label(root, date.today().strftime("%A, %d %B"), "#9399b2", 10).pack(fill="x", padx=20)
    bar = tk.Canvas(root, width=440, height=8, bg="#313244", highlightthickness=0)
    bar.pack(padx=20, pady=(10, 4))
    summary = label(root, "Working them out...", "#9399b2", 10)
    summary.pack(fill="x", padx=20, pady=(0, 6))

    def update_summary(tasks):
        progress = load_progress()
        states = [progress.get(t, "todo") for t in tasks]
        bar.delete("all")
        x = 0
        for status in ("done", "doing"):
            size = 440 * states.count(status) / len(tasks)
            bar.create_rectangle(x, 0, x + size, 8, fill=LOOK[status][0], width=0)
            x += size
        summary.config(text=f"{states.count('done')} done  \u00b7  {states.count('doing')} doing  \u00b7  "
                            f"{states.count('todo')} to do      (click a task to change it)")

    def card(task, tasks):
        frame = tk.Frame(root, bg="#1e1e2e", cursor="hand2")
        frame.pack(fill="x", padx=20, pady=5)
        stripe = tk.Frame(frame, width=5)
        stripe.pack(side="left", fill="y")
        body = tk.Frame(frame, bg="#1e1e2e")
        body.pack(side="left", fill="x", expand=True, padx=12, pady=8)
        badge = label(body, "", size=9, weight="bold", bg="#1e1e2e")
        badge.pack(fill="x")
        text = label(body, task, bg="#1e1e2e")
        text.pack(fill="x")

        def paint():
            status = load_progress().get(task, "todo")
            color, name = LOOK[status]
            stripe.config(bg=color)
            badge.config(text=name, fg=color)
            text.config(fg="#6c7086" if status == "done" else "#cdd6f4",
                        font=("Segoe UI", 11, "overstrike" if status == "done" else "normal"))
            update_summary(tasks)

        def advance(event):
            status = load_progress().get(task, "todo")
            set_status(task, STATUSES[(STATUSES.index(status) + 1) % 3])
            paint()

        for widget in (frame, stripe, body, badge, text):
            widget.bind("<Button-1>", advance)
        paint()

    result = []
    worker = threading.Thread(target=lambda: result.extend(todays_goals()), daemon=True)
    worker.start()

    def check():
        if worker.is_alive():
            return root.after(300, check)
        tasks = result or ["Something went wrong. Open the Orbit app and try there."]
        for task in tasks:
            card(task, tasks)

    def open_orbit():
        subprocess.Popen([sys.executable, str(orbit.HOME / "orbit_app.py")], cwd=orbit.HOME)
        root.destroy()

    def close():
        orbit.backup()
        root.destroy()

    tk.Button(root, text="Open Orbit", command=open_orbit, bg="#cba6f7", fg="#11111b",
              relief="flat", font=("Segoe UI", 10), padx=14).pack(side="bottom", pady=12)
    root.protocol("WM_DELETE_WINDOW", close)

    check()
    root.mainloop()


def install(at):
    target = orbit.HOME / "orbit_daily.py"
    if Path(__file__).resolve() != target.resolve():
        shutil.copy(__file__, target)
    q = lambda s: str(s).replace("'", "''")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    script = f"""$ErrorActionPreference = 'Stop'
$action = New-ScheduledTaskAction -Execute '{q(pythonw)}' -Argument '"{q(target)}"' -WorkingDirectory '{q(orbit.HOME)}'
$trigger = New-ScheduledTaskTrigger -Daily -At '{at}'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName 'OrbitDaily' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
"""
    if subprocess.run(["powershell", "-NoProfile", "-Command", script]).returncode == 0:
        print(f"Installed. Today's goals will appear daily at {at}.")
    else:
        print("Install failed. Try PowerShell opened with 'Run as administrator'.")


def main():
    if "--install" in sys.argv:
        at = sys.argv[-1] if re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", sys.argv[-1]) else "09:00"
        return install(at)
    if os.name == "nt":  # stop black windows flashing when run by pythonw
        run = subprocess.run
        subprocess.run = lambda *a, **k: run(*a, creationflags=subprocess.CREATE_NO_WINDOW, **k)
    show()


if __name__ == "__main__":
    main()
