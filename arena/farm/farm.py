import os
import re
import glob
import time
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
import requests
from flask import Flask, jsonify, render_template_string

JURY_URL = os.environ.get("JURY_URL", "http://10.60.0.10:8080/submit")
TEAM_TOKEN = os.environ.get("TEAM_TOKEN", "team1-token")
TARGETS = os.environ.get("TARGETS", "10.60.2.10").split(",")
SPLOITS_DIR = os.environ.get("SPLOITS_DIR", "/sploits")
INTERVAL = int(os.environ.get("FARM_INTERVAL", "30"))
FLAG_RE = re.compile(r"SibCTF\{[A-Za-z0-9_=-]+\}")

app = Flask(__name__)
LOCK = threading.Lock()
seen_flags = set()
stats = {"accepted": 0, "duplicate": 0, "rejected": 0, "runs": []}


def run_single(sploit_path, target):
    name = os.path.basename(sploit_path)
    try:
        res = subprocess.run(
            ["python3", sploit_path, target],
            capture_output=True,
            text=True,
            timeout=15,
        )
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        found = list(set(FLAG_RE.findall(out)))
        new_flags = []
        with LOCK:
            for f in found:
                if f not in seen_flags:
                    seen_flags.add(f)
                    new_flags.append(f)

        submitted_info = []
        if new_flags:
            r = requests.post(
                JURY_URL,
                headers={"X-Team-Token": TEAM_TOKEN},
                json={"flags": new_flags},
                timeout=5,
            )
            if r.status_code == 200:
                for item in r.json().get("results", []):
                    st = item.get("status", "")
                    with LOCK:
                        if st == "OK":
                            stats["accepted"] += 1
                        elif st == "ERR_DUPLICATE":
                            stats["duplicate"] += 1
                        else:
                            stats["rejected"] += 1
                    submitted_info.append(f"{item['flag']} -> {st}")

        return {
            "time": time.strftime("%H:%M:%S"),
            "sploit": name,
            "target": target,
            "found": len(found),
            "new": len(new_flags),
            "details": ", ".join(submitted_info) if submitted_info else (out.strip()[:140] or "no flags"),
        }
    except Exception as e:
        return {
            "time": time.strftime("%H:%M:%S"),
            "sploit": name,
            "target": target,
            "found": 0,
            "new": 0,
            "details": f"ERROR: {e}",
        }


def farm_loop():
    time.sleep(5)
    while True:
        scripts = sorted(
            p for p in glob.glob(os.path.join(SPLOITS_DIR, "*.py"))
            if not os.path.basename(p).startswith("_")
        )
        if scripts:
            tasks = [(s, t.strip()) for s in scripts for t in TARGETS if t.strip()]
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda pair: run_single(*pair), tasks))
            with LOCK:
                stats["runs"] = (results + stats["runs"])[:60]
        time.sleep(INTERVAL)


FARM_HTML = """<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>DNK / SibCTF Sploit Farm</title>
  <meta http-equiv="refresh" content="5">
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 24px; }
    h1 { color: #a78bfa; margin-bottom: 6px; }
    .cards { display: flex; gap: 14px; margin-bottom: 18px; flex-wrap: wrap; }
    .card { background: #1e293b; padding: 12px 18px; border-radius: 8px; }
    table { width: 100%; border-collapse: collapse; background: #1e293b; border-radius: 8px; overflow: hidden; font-size: 13px; }
    th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid #334155; }
    th { background: #0b1220; color: #cbd5e1; text-transform: uppercase; font-size: 12px; }
  </style>
</head>
<body>
  <h1>DNK / SibCTF Sploit Farm</h1>
  <p>Drop <code>*.py</code> sploits into <code>ad_arena/sploits/</code> (files starting with <code>_</code> are ignored). Target IP (<code>10.60.2.10</code>) is passed in <code>sys.argv[1]</code>.</p>
  <div class="cards">
    <div class="card">Active sploits: <b>{{ active|length }}</b> ({{ active|join(', ') or 'none' }})</div>
    <div class="card">Accepted: <b style="color:#4ade80">{{ stats.accepted }}</b></div>
    <div class="card">Duplicate: <b>{{ stats.duplicate }}</b></div>
    <div class="card">Rejected: <b style="color:#f87171">{{ stats.rejected }}</b></div>
  </div>
  <table>
    <thead><tr><th>Time</th><th>Sploit</th><th>Target</th><th>Found</th><th>New</th><th>Details</th></tr></thead>
    <tbody>
      {% for r in stats.runs %}
      <tr>
        <td>{{ r.time }}</td><td>{{ r.sploit }}</td><td>{{ r.target }}</td>
        <td>{{ r.found }}</td><td>{{ r.new }}</td><td><code>{{ r.details }}</code></td>
      </tr>
      {% endfor %}
    </tbody>
  </table>
</body>
</html>"""


@app.route("/")
def index():
    active = sorted(
        os.path.basename(p)
        for p in glob.glob(os.path.join(SPLOITS_DIR, "*.py"))
        if not os.path.basename(p).startswith("_")
    )
    with LOCK:
        snap = {
            "accepted": stats["accepted"],
            "duplicate": stats["duplicate"],
            "rejected": stats["rejected"],
            "runs": list(stats["runs"]),
        }
    return render_template_string(FARM_HTML, active=active, stats=snap)


@app.route("/api/stats")
def api_stats():
    with LOCK:
        return jsonify(stats)


if __name__ == "__main__":
    threading.Thread(target=farm_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=8888, threaded=True)
