"""A small window with today's goals, worked out from your long-term goals.

  python orbit_daily.py --install 09:00   (show it every day at this time, 24-hour clock)
  python orbit_daily.py                   (show it now)
"""
import os, re, shutil, subprocess, sys, threading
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


def mark_done(task):
    with open(orbit.HOME / "state.md", "a", encoding="utf-8") as notes:
        notes.write(f"\n- Done on {date.today()}: {task}\n")
    orbit.backup()


def show():
    import tkinter as tk
    root = tk.Tk()
    root.title("Orbit - Today")
    width = 480  # the height grows to fit the text
    root.geometry(f"+{root.winfo_screenwidth() - width - 20}+40")
    root.minsize(width, 200)
    root.configure(bg="#11111b")
    root.attributes("-topmost", True)
    style = {"bg": "#11111b", "fg": "#cdd6f4", "font": ("Segoe UI", 11), "wraplength": 420, "justify": "left"}
    tk.Frame(root, bg="#cba6f7", height=3).pack(fill="x")
    tk.Label(root, text="O R B I T", **{**style, "fg": "#89dceb", "font": ("Segoe UI", 9, "bold")}).pack(anchor="w", padx=20, pady=(14, 0))
    tk.Label(root, text="Today's goals", **{**style, "fg": "#e6e9ff", "font": ("Segoe UI", 18, "bold")}).pack(anchor="w", padx=20)
    tk.Label(root, text=date.today().strftime("%A, %d %B"), **{**style, "fg": "#9399b2", "font": ("Segoe UI", 10)}).pack(anchor="w", padx=20, pady=(0, 8))
    waiting = tk.Label(root, text="Working them out...", **style)
    waiting.pack()

    result = []
    worker = threading.Thread(target=lambda: result.extend(todays_goals()), daemon=True)
    worker.start()

    def check():
        if worker.is_alive():
            return root.after(300, check)
        waiting.destroy()
        for task in result or ["Something went wrong. Open the Orbit app and try there."]:
            box = tk.Checkbutton(root, text=task, anchor="w", selectcolor="#313244",
                                 activebackground="#26263a", activeforeground="#cdd6f4", padx=10, pady=8,
                                 cursor="hand2", **{**style, "bg": "#1e1e2e"})
            box.config(command=lambda b=box, t=task: (b.config(state="disabled"), mark_done(t)))
            box.pack(fill="x", padx=20, pady=4)

    def open_orbit():
        subprocess.Popen([sys.executable, str(orbit.HOME / "orbit_app.py")], cwd=orbit.HOME)
        root.destroy()

    tk.Button(root, text="Open Orbit", command=open_orbit, bg="#cba6f7", fg="#11111b",
              relief="flat", font=("Segoe UI", 10), padx=14).pack(side="bottom", pady=12)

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
