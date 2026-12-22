"""Flask dashboard for the God channel."""
import json
import threading
import time
from pathlib import Path
from flask import Flask, jsonify, request, render_template_string

from .config import DATA_DIR, LOG_DIR
from .sim import Simulation

app = Flask(__name__)
SIM = None
SIM_THREAD = None

HTML = """
<!doctype html>
<html><head><title>Genesis God Dashboard</title>
<style>
body{font-family:system-ui;background:#0b0f14;color:#e6edf3;margin:20px}
.card{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:16px;margin:10px 0}
h1{color:#7ee787} h2{color:#58a6ff}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.stat{font-size:28px;font-weight:bold;color:#7ee787}
button{background:#238636;color:#fff;border:none;padding:8px 14px;border-radius:6px;cursor:pointer;margin:4px}
pre{white-space:pre-wrap;background:#0d1117;padding:10px;border-radius:6px;max-height:300px;overflow:auto}
</style></head><body>
<h1>Genesis — God Dashboard</h1>
<div class="grid">
  <div class="card"><div>Population</div><div class="stat" id="pop">-</div></div>
  <div class="card"><div>Humans</div><div class="stat" id="hum">-</div></div>
  <div class="card"><div>Discoveries</div><div class="stat" id="disc">-</div></div>
  <div class="card"><div>LLM calls</div><div class="stat" id="llm">-</div></div>
</div>
<div class="card">
  <h2>Miracles</h2>
  <button onclick="miracle('abundant_food')">Abundant Food</button>
  <button onclick="miracle('heal_all')">Heal All</button>
  <button onclick="miracle('storm')">Storm</button>
</div>
<div class="card"><h2>Recent Prayers</h2><pre id="prayers"></pre></div>
<div class="card"><h2>Myths (agents' voice)</h2><pre id="myths"></pre></div>
<div class="card"><h2>Events</h2><pre id="events"></pre></div>
<script>
async function refresh(){
  const r=await fetch('/api/state'); const d=await r.json();
  document.getElementById('pop').textContent=d.population??'-';
  document.getElementById('hum').textContent=d.humans??'-';
  document.getElementById('disc').textContent=d.discoveries??'-';
  document.getElementById('llm').textContent=d.llm_calls??'-';
  document.getElementById('prayers').textContent=JSON.stringify(d.prayers||[],null,2);
  document.getElementById('myths').textContent=JSON.stringify(d.myths||[],null,2);
  document.getElementById('events').textContent=JSON.stringify(d.events||{},null,2);
}
async function miracle(t){ await fetch('/api/miracle',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({type:t})}); refresh(); }
setInterval(refresh,2000); refresh();
</script></body></html>
"""

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/state")
def state():
    if SIM is not None:
        return jsonify(SIM.god.dashboard_state(SIM.creatures, SIM.world) | {"llm_calls": SIM.voice.call_count,
            "discoveries": SIM.discovery.progress_score()})
    # fallback to files
    try:
        gs = json.loads((DATA_DIR/"god_state.json").read_text())
    except Exception:
        gs = {}
    try:
        rl = json.loads((LOG_DIR/"run_log.json").read_text())
    except Exception:
        rl = {}
    return jsonify({
        "population": rl.get("final_population"),
        "humans": rl.get("final_humans"),
        "discoveries": rl.get("discovery_progress"),
        "llm_calls": rl.get("llm_calls"),
        "events": gs.get("events", {}),
        "prayers": gs.get("prayers", [])[-20:],
        "myths": gs.get("myths", [])[-10:],
    })

@app.route("/api/miracle", methods=["POST"])
def miracle():
    data = request.get_json(force=True)
    mtype = data.get("type","abundant_food")
    if SIM is not None:
        SIM.god.trigger_miracle(mtype, SIM.tick)
        return jsonify({"ok": True})
    # queue to file
    q = DATA_DIR / "miracle_queue.json"
    try:
        arr = json.loads(q.read_text()) if q.exists() else []
    except Exception:
        arr = []
    arr.append({"type": mtype})
    q.write_text(json.dumps(arr))
    return jsonify({"ok": True, "queued": True})

def start_sim(ticks=2000):
    global SIM, SIM_THREAD
    SIM = Simulation(ticks=ticks, seed=42)
    def worker():
        SIM.run(verbose=False)
    SIM_THREAD = threading.Thread(target=worker, daemon=True)
    SIM_THREAD.start()

if __name__ == "__main__":
    import os
    if os.getenv("RUN_SIM","0") == "1":
        start_sim(int(os.getenv("SIM_TICKS","500")))
    app.run(host="127.0.0.1", port=5000, debug=False)