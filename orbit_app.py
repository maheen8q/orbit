"""Orbit in its own app window. Keep orbit.py installed; this is only the screen.

  python orbit_app.py --install   (once)
  python orbit_app.py             (open it now)
"""
import json, os, shutil, subprocess, sys, threading, time, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path.home() / "orbit"))
import orbit

PORT = 8765
URL = f"http://127.0.0.1:{PORT}/"
chat, lock, last_ping = [], threading.Lock(), 0.0

PAGE = """<!doctype html><meta charset="utf-8"><title>Orbit</title>
<style>
body{margin:0;height:100vh;display:flex;flex-direction:column;background:#11111b;color:#cdd6f4;font:15px/1.5 Segoe UI,sans-serif}
header{display:flex;justify-content:space-between;align-items:center;padding:12px 18px;border-bottom:1px solid #313244}
h1{margin:0;font-size:18px;color:#cba6f7}
#log{flex:1;overflow:auto;padding:18px}
.m{white-space:pre-wrap;background:#1e1e2e;border-radius:10px;padding:12px 14px;margin:0 0 12px;max-width:80%}
.me{margin-left:auto;background:#45475a}
form{display:flex;gap:8px;padding:12px 18px}
input,textarea{flex:1;background:#1e1e2e;color:inherit;border:1px solid #45475a;border-radius:8px;padding:10px;font:inherit}
button{background:#cba6f7;color:#11111b;border:0;border-radius:8px;padding:8px 14px;font:inherit;cursor:pointer}
#goals{display:none;flex-direction:column;gap:8px;padding:12px 18px}
textarea{height:130px}
</style>
<header><h1>Orbit</h1><button id="edit">Goals</button></header>
<div id="goals"><label>Your long-term goals, one per line</label><textarea id="text"></textarea><button id="save">Save goals</button></div>
<div id="log"></div>
<form id="f"><input id="msg" placeholder="done, stuck, I have 30 minutes..." autofocus><button>Send</button></form>
<script>
const $ = id => document.getElementById(id);
async function call(path, data) {
  const r = await fetch(path, {method: "POST", headers: {"X-Orbit": "1"}, body: JSON.stringify(data || {})});
  return r.json();
}
function add(text, mine) {
  const d = document.createElement("div");
  d.className = mine ? "m me" : "m";
  d.textContent = text.replace(/\\*\\*|`/g, "");
  $("log").append(d);
  $("log").scrollTop = $("log").scrollHeight;
  return d;
}
async function ask(message) {
  const wait = add("Thinking...");
  try { wait.textContent = (await call("/ask", {message})).reply.replace(/\\*\\*|`/g, ""); }
  catch { wait.textContent = "Orbit stopped. Close this window and open it again."; }
}
const first = "I just opened my laptop. What should I do right now?";
$("f").onsubmit = e => {
  e.preventDefault();
  const m = $("msg").value.trim();
  if (!m) return;
  $("msg").value = "";
  add(m, true);
  ask(m);
};
$("edit").onclick = () => $("goals").style.display = $("goals").style.display === "flex" ? "none" : "flex";
$("save").onclick = async () => {
  await call("/goals", {text: $("text").value});
  $("goals").style.display = "none";
  ask("I updated my goals. What should I do right now?");
};
setInterval(() => call("/ping"), 5000);
call("/ping").then(r => {
  $("text").value = r.goals;
  if (r.goals.trim()) ask(first); else $("goals").style.display = "flex";
});
</script>"""


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, kind="application/json"):
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        return self.headers.get("Host") == f"127.0.0.1:{PORT}"

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        if self.path == "/age":
            return self.send(json.dumps(time.time() - last_ping))
        self.send(PAGE, "text/html")

    def do_POST(self):
        global last_ping
        # The custom header stops other websites from calling Orbit.
        if not self.local() or self.headers.get("X-Orbit") != "1":
            return self.send_error(403)
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        last_ping = time.time()
        if self.path == "/ask":
            with lock:
                message = data["message"]
                reply = orbit.ask(message, chat)
                chat.extend(["Me: " + message, "Orbit: " + reply])
                orbit.backup()
            return self.send(json.dumps({"reply": reply}))
        if self.path == "/goals":
            (orbit.HOME / "goals.md").write_text(data["text"].strip() + "\n", encoding="utf-8")
        self.send(json.dumps({"goals": orbit.read("goals.md")}))


def show_window():
    for root in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        for exe in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            path = Path(os.environ.get(root, "missing")) / exe
            if path.exists():
                return subprocess.Popen([str(path), "--app=" + URL])
    webbrowser.open(URL)


def install():
    target = orbit.HOME / "orbit_app.py"
    if Path(__file__).resolve() != target.resolve():
        shutil.copy(__file__, target)
    orbit.install()
    q = lambda s: str(s).replace("'", "''")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    script = f"""$ErrorActionPreference = 'Stop'
$action = New-ScheduledTaskAction -Execute '{q(pythonw)}' -Argument '"{q(target)}"' -WorkingDirectory '{q(orbit.HOME)}'
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances Parallel
Set-ScheduledTask -TaskName 'Orbit' -Action $action -Settings $settings | Out-Null
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Orbit.lnk'))
$link.TargetPath = '{q(pythonw)}'
$link.Arguments = '"{q(target)}"'
$link.Save()
"""
    if subprocess.run(["powershell", "-NoProfile", "-Command", script]).returncode == 0:
        print("App installed. There is an Orbit icon on your desktop.")
    else:
        print("Install failed. Try PowerShell opened with 'Run as administrator'.")


def main():
    if "--install" in sys.argv:
        return install()
    # Under pythonw, stop agy and git from flashing black windows.
    if os.name == "nt":
        run = subprocess.run
        subprocess.run = lambda *a, **k: run(*a, creationflags=subprocess.CREATE_NO_WINDOW, **k)
    orbit.setup_files()
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        # Orbit is already running: open a window only if none is showing.
        if float(urllib.request.urlopen(URL + "age", timeout=5).read()) > 90:
            show_window()
        return
    show_window()
    server.serve_forever()


if __name__ == "__main__":
    main()