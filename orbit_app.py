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
*{box-sizing:border-box}
body{margin:0;height:100vh;display:flex;flex-direction:column;color:#e6e9ff;font:15px/1.6 "Segoe UI",sans-serif;
 background:radial-gradient(900px 500px at 85% -10%,#3b2a6b 0,transparent 60%),radial-gradient(700px 500px at -10% 110%,#123a5c 0,transparent 60%),#0b0b14}
header{display:flex;justify-content:space-between;align-items:center;padding:14px 20px;border-bottom:1px solid #ffffff14}
.brand{display:flex;align-items:center;gap:14px}
.logo{width:34px;height:34px;border:1.5px solid #cba6f766;border-radius:50%;position:relative;animation:spin 6s linear infinite}
.logo:before{content:"";position:absolute;inset:10px;border-radius:50%;background:linear-gradient(135deg,#cba6f7,#89dceb);box-shadow:0 0 16px #cba6f7}
.logo:after{content:"";position:absolute;top:-4px;left:12px;width:7px;height:7px;border-radius:50%;background:#89dceb;box-shadow:0 0 8px #89dceb}
@keyframes spin{to{transform:rotate(360deg)}}
h1{margin:0;font-size:15px;letter-spacing:.35em;text-transform:uppercase}
#now{font-size:12px;color:#9399b2}
#log{flex:1;overflow:auto;padding:20px}
.m{white-space:pre-wrap;width:fit-content;max-width:82%;margin:0 0 14px;padding:13px 16px;border-radius:4px 18px 18px 18px;
 background:#ffffff0d;border:1px solid #ffffff17;animation:rise .35s ease-out}
.me{margin-left:auto;border-radius:18px 4px 18px 18px;background:linear-gradient(135deg,#7c5cff,#4f7cff);border:0}
.wait{animation:pulse 1.2s ease-in-out infinite}
@keyframes rise{from{opacity:0;transform:translateY(8px)}}
@keyframes pulse{50%{opacity:.35}}
#chips{display:flex;gap:8px;flex-wrap:wrap;padding:0 20px}
form{display:flex;gap:10px;padding:14px 20px 20px}
input,textarea{flex:1;color:inherit;font:inherit;outline:0;background:#ffffff0a;border:1px solid #ffffff1f;border-radius:14px;padding:12px 16px}
input:focus,textarea:focus{border-color:#cba6f7;box-shadow:0 0 0 3px #cba6f733}
button{font:inherit;cursor:pointer;border:0;border-radius:14px;padding:9px 18px;font-weight:600;color:#0b0b14;background:linear-gradient(135deg,#cba6f7,#89dceb)}
button:hover{filter:brightness(1.12)}
#edit,#chips button{background:#ffffff0d;color:#cdd6f4;border:1px solid #ffffff1f;font-weight:400}
#chips button{font-size:13px;padding:5px 14px;border-radius:99px}
#goals{display:none;flex-direction:column;gap:8px;padding:14px 20px}
textarea{height:130px}
</style>
<header><div class="brand"><div class="logo"></div><div><h1>Orbit</h1><div id="now"></div></div></div><button id="edit">Goals</button></header>
<div id="goals"><label>Your long-term goals, one per line</label><textarea id="text"></textarea><button id="save">Save goals</button></div>
<div id="log"></div>
<div id="chips"><button>What now?</button><button>Done</button><button>I'm stuck</button><button>I have 30 minutes</button></div>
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
  wait.classList.add("wait");
  try { wait.textContent = (await call("/ask", {message})).reply.replace(/\\*\\*|`/g, ""); }
  catch { wait.textContent = "Orbit stopped. Close this window and open it again."; }
  wait.classList.remove("wait");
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
document.querySelectorAll("#chips button").forEach(b => b.onclick = () => { add(b.textContent, true); ask(b.textContent); });
const tick = () => $("now").textContent = new Date().toLocaleString([], {weekday: "long", hour: "2-digit", minute: "2-digit"});
tick();
setInterval(tick, 10000);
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
