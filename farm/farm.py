import os
import re
import glob
import time
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
import requests
from flask import Flask, jsonify, render_template_string

JURY_URL = os.environ.get("JURY_URL", "http://10.60.0.10:8080/flags")
SUBMIT_MODE = os.environ.get("SUBMIT_MODE", "forcad").lower()  # "forcad" (PUT /flags) or "json" (POST /submit)
TEAM_TOKEN = os.environ.get("TEAM_TOKEN", "CHANGE_ME")
TARGETS = [t.strip() for t in os.environ.get("TARGETS", "10.60.2.10").split(",") if t.strip()]
SPLOITS_DIR = os.environ.get("SPLOITS_DIR", "/sploits")
INTERVAL = int(os.environ.get("FARM_INTERVAL", "30"))
TIMEOUT = int(os.environ.get("SPLOIT_TIMEOUT", "15"))
FLAG_RE = re.compile(os.environ.get("FLAG_REGEX", r"[A-Z0-9]{31}=|SibCTF\{[A-Za-z0-9_=-]+\}"))

app = Flask(__name__)
LOCK = threading.Lock()
seen_flags = set()
stats = {"accepted": 0, "duplicate": 0, "rejected": 0, "runs": []}


def submit_flags(flags):
    headers = {"X-Team-Token": TEAM_TOKEN}
    out = []
    if SUBMIT_MODE == "forcad":
        r = requests.put(JURY_URL, headers=headers, json=flags, timeout=6)
        if r.status_code == 200:
            for item in r.json():
                ok = bool(item.get("status"))
                msg = str(item.get("msg", ""))
                with LOCK:
                    if ok:
                        stats["accepted"] += 1
                    elif "dup" in msg.lower():
                        stats["duplicate"] += 1
                    else:
                        stats["rejected"] += 1
                out.append(f"{item.get('flag')} -> {'OK' if ok else msg}")
        else:
            out.append(f"HTTP {r.status_code}: {r.text[:100]}")
    else:
        r = requests.post(JURY_URL, headers=headers, json={"flags": flags}, timeout=6)
        if r.status_code == 200:
            for item in r.json().get("results", []):
                st = item.get("status", "")
                with LOCK:
                    if st == "OK":
                        stats["accepted"] += 1
                    elif "DUP" in st:
                        stats["duplicate"] += 1
                    else:
                        stats["rejected"] += 1
                out.append(f"{item.get('flag')} -> {st}")
        else:
            out.append(f"HTTP {r.status_code}: {r.text[:100]}")
    return out


def run_single(sploit_path, target):
    name = os.path.basename(sploit_path)
    try:
        res = subprocess.run(
            ["python3", sploit_path, target],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        found = list(set(FLAG_RE.findall(out)))
        new_flags = []
        with LOCK:
            for f in found:
                if f not in seen_flags:
                    seen_flags.add(f)
                    new_flags.append(f)

        submitted_info = submit_flags(new_flags) if new_flags else []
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
    time.sleep(3)
    while True:
        scripts = sorted(
            p for p in glob.glob(os.path.join(SPLOITS_DIR, "*.py"))
            if not os.path.basename(p).startswith("_")
        )
        if scripts and TARGETS:
            tasks = [(s, t) for s in scripts for t in TARGETS]
            with ThreadPoolExecutor(max_workers=12) as pool:
                results = list(pool.map(lambda pair: run_single(*pair), tasks))
            with LOCK:
                stats["runs"] = (results + stats["runs"])[:80]
        time.sleep(INTERVAL)


FARM_HTML = """<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>A/D Sploit Farm</title>
  <meta http-equiv="refresh" content="5">
  <style>
    body { font-family: system-ui, sans-serif; background: #070a13; color: #e2e8f0; margin: 24px; }
    h1 { color: #a78bfa; margin-bottom: 6px; }
    .cards { display: flex; gap: 14px; margin-bottom: 18px; flex-wrap: wrap; }
    .card { background: #0f1629; border: 1px solid rgba(148,163,184,0.16); padding: 12px 18px; border-radius: 10px; }
    table { width: 100%; border-collapse: collapse; background: #0f1629; border-radius: 10px; overflow: hidden; font-size: 13px; }
    th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid rgba(148,163,184,0.12); }
    th { background: #0b1020; color: #94a3b8; text-transform: uppercase; font-size: 11px; letter-spacing: 0.08em; }
  </style>
</head>
<body>
  <h1>A/D Sploit Farm</h1>
  <p>Drop <code>*.py</code> sploits into <code>sploits/</code> (files starting with <code>_</code> are ignored). Mode: <b>{{ mode }}</b> | Jury: <code>{{ jury }}</code></p>
  <div class="cards">
    <div class="card">Active sploits: <b>{{ active|length }}</b> ({{ active|join(', ') or 'none' }})</div>
    <div class="card">Targets: <b>{{ targets|length }}</b></div>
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
    return render_template_string(FARM_HTML, active=active, targets=TARGETS, mode=SUBMIT_MODE, jury=JURY_URL, stats=snap)


@app.route("/api/stats")
def api_stats():
    with LOCK:
        return jsonify(stats)


if __name__ == "__main__":
    threading.Thread(target=farm_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=8888, threaded=True)
