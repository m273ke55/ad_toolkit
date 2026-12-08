import os
import time
import secrets
import threading
import socketserver
import requests
from flask import Flask, request, jsonify, render_template_string

TICK_SECONDS = int(os.environ.get("TICK_SECONDS", "45"))
FLAG_TTL_TICKS = 6

TEAMS = {
    "team1": {"name": "OurTeam", "host": "10.60.1.10", "token": "team1-token"},
    "team2": {"name": "EnemyTeam", "host": "10.60.2.10", "token": "team2-token"},
}
SERVICE_META = [
    ("DNK_blackLine", "DNK BLACKLINE"),
    ("DNK_news", "DNK NEWS"),
    ("SMP", "SPACE PIGEON MAIL"),
    ("DNK_web", "SPACE WEB SITE"),
]
SERVICES = [k for k, _ in SERVICE_META]
TOKEN_TO_TEAM = {v["token"]: k for k, v in TEAMS.items()}

STATE_LOCK = threading.Lock()
state = {
    "tick": 0,
    "round_started_at": time.time(),
    "teams": {
        t: {
            "services": {
                s: {
                    "status": "UP",
                    "message": "Waiting for first tick",
                    "up_ticks": 0,
                    "total_ticks": 0,
                    "gained": 0,
                    "lost": 0,
                    "fp": 0.0,
                }
                for s in SERVICES
            }
        }
        for t in TEAMS
    },
    "flags": {},
    "attack_data": {s: {info["host"]: [] for info in TEAMS.values()} for s in SERVICES},
    "submitted": {t: set() for t in TEAMS},
    "events": [],
}

app = Flask(__name__)


def log_event(msg):
    ts = time.strftime("%H:%M:%S")
    with STATE_LOCK:
        state["events"].insert(0, f"[{ts}] {msg}")
        state["events"] = state["events"][:50]


def check_dnk_news(host, flag):
    base = f"http://{host}:3000"
    s = requests.Session()
    r = s.get(f"{base}/", timeout=6)
    if r.status_code != 200:
        return "DOWN", f"index HTTP {r.status_code}", None

    uname = f"chk_{secrets.token_hex(5)}"
    pwd = secrets.token_hex(8)
    r = s.post(
        f"{base}/register",
        data={"username": uname, "password": pwd, "email": f"{uname}@dnk.space", "is_journalist": "on"},
        timeout=6,
    )
    if r.status_code not in (200, 302):
        return "MUMBLE", f"register HTTP {r.status_code}", None

    r = s.post(f"{base}/login", data={"username": uname, "password": pwd}, timeout=6)
    if r.status_code not in (200, 302):
        return "MUMBLE", f"login HTTP {r.status_code}", None

    r = s.post(
        f"{base}/news/create",
        data={
            "title": f"Report {secrets.token_hex(4)}",
            "content": flag,
            "category": "Орбитальная добыча",
            "is_private": "on",
        },
        timeout=6,
        allow_redirects=True,
    )
    if r.status_code != 200:
        return "MUMBLE", f"create HTTP {r.status_code}", None
    if flag not in r.text:
        return "CORRUPT", "flag missing in created private news", None
    return "UP", "OK: flag planted & verified", uname


def check_smp(host, flag):
    base = f"http://{host}:7000"
    r = requests.get(f"{base}/health", timeout=6)
    if r.status_code != 200 or "OK" not in r.text:
        return "DOWN", f"health HTTP {r.status_code}", None

    uname = f"p_{secrets.token_hex(5)}"
    pwd = secrets.token_hex(8)
    r = requests.post(f"{base}/api/register", json={"username": uname, "password": pwd}, timeout=6)
    if r.status_code != 200:
        return "MUMBLE", f"register HTTP {r.status_code}", None
    token = r.json().get("token")
    hdrs = {"Authorization": f"Bearer {token}"}

    r = requests.post(
        f"{base}/api/pigeons",
        headers=hdrs,
        json={"name": f"pg_{secrets.token_hex(3)}", "color": "gray", "age": 2, "description": "courier"},
        timeout=6,
    )
    if r.status_code != 200:
        return "MUMBLE", f"pigeon HTTP {r.status_code}", None
    pid = r.json().get("id")

    r = requests.post(
        f"{base}/api/messages",
        headers=hdrs,
        json={"pigeon_id": pid, "recipient_username": uname, "subject": "secret", "content": flag},
        timeout=6,
    )
    if r.status_code != 200:
        return "MUMBLE", f"send_msg HTTP {r.status_code}", None
    mid = r.json().get("id")

    r = requests.get(f"{base}/api/messages", params={"message_id": mid}, timeout=6)
    if r.status_code != 200:
        return "MUMBLE", f"get_msg HTTP {r.status_code}", None
    if flag not in r.text:
        return "CORRUPT", "flag missing in pigeon message", None
    return "UP", "OK: flag planted & verified", uname


def check_blackline(host, flag):
    r = requests.get(f"http://{host}:8080/healthz", timeout=6)
    if r.status_code != 200:
        return "DOWN", f"healthz HTTP {r.status_code}", None

    base = f"http://{host}:8081"
    email = f"u_{secrets.token_hex(5)}@dnk.local"
    pwd = secrets.token_hex(8)
    r = requests.post(
        f"{base}/api/auth/register",
        json={"email": email, "password": pwd, "role": "fleet", "name": "Checker"},
        timeout=6,
    )
    if r.status_code != 200:
        return "MUMBLE", f"register HTTP {r.status_code}", None

    r = requests.post(f"{base}/api/auth/login", json={"email": email, "password": pwd}, timeout=6)
    if r.status_code != 200:
        return "MUMBLE", f"login HTTP {r.status_code}", None
    jwt_tok = r.json().get("jwt")
    hdrs = {"Authorization": f"Bearer {jwt_tok}"}

    r = requests.put(f"{base}/api/profile/secrets", headers=hdrs, json={"profile_flag": flag}, timeout=6)
    if r.status_code != 200:
        return "MUMBLE", f"put_secret HTTP {r.status_code}", None

    r = requests.get(f"{base}/api/profile/secrets", headers=hdrs, timeout=6)
    if r.status_code != 200:
        return "MUMBLE", f"get_secret HTTP {r.status_code}", None
    if flag not in r.text:
        return "CORRUPT", "flag missing in profile_secrets", None
    return "UP", "OK: flag planted & verified", email


def check_dnk_web(host, flag):
    r = requests.get(f"http://{host}:5001/health", timeout=6)
    if r.status_code != 200:
        return "DOWN", f"health HTTP {r.status_code}", None

    base = f"http://{host}:5000"
    uname = f"op_{secrets.token_hex(5)}"
    pwd = secrets.token_hex(8)
    r = requests.post(
        f"{base}/api/auth/register",
        json={
            "username": uname,
            "password": pwd,
            "role": "operator",
            "full_name": "Checker Operator",
            "contact": flag,
        },
        timeout=6,
    )
    if r.status_code != 201:
        return "MUMBLE", f"register HTTP {r.status_code}", None

    r = requests.post(f"{base}/api/auth/login", json={"username": uname, "password": pwd}, timeout=6)
    if r.status_code != 200:
        return "MUMBLE", f"login HTTP {r.status_code}", None
    token = r.json().get("token")
    hdrs = {"Authorization": f"Bearer {token}"}

    r = requests.get(f"{base}/api/auth/profile", headers=hdrs, timeout=6)
    if r.status_code != 200:
        return "MUMBLE", f"profile HTTP {r.status_code}", None
    if flag not in r.text:
        return "CORRUPT", "flag missing in user profile", None
    return "UP", "OK: flag planted & verified", uname


CHECKERS = {
    "DNK_blackLine": check_blackline,
    "DNK_news": check_dnk_news,
    "SMP": check_smp,
    "DNK_web": check_dnk_web,
}


def checker_loop():
    time.sleep(5)
    while True:
        with STATE_LOCK:
            state["tick"] += 1
            state["round_started_at"] = time.time()
            tick = state["tick"]

        for team_id, info in TEAMS.items():
            host = info["host"]
            for svc, fn in CHECKERS.items():
                short_svc = svc.lower().replace("dnk_", "")
                flag = f"SibCTF{{{short_svc}_t{tick}_{team_id}_{secrets.token_hex(4)}}}"
                flag_id = None
                try:
                    status, msg, flag_id = fn(host, flag)
                except requests.exceptions.ConnectionError:
                    status, msg = "DOWN", "connection refused"
                except requests.exceptions.Timeout:
                    status, msg = "DOWN", "request timeout"
                except Exception as e:
                    status, msg = "CHECKER_ERROR", str(e)[:80]

                with STATE_LOCK:
                    svc_st = state["teams"][team_id]["services"][svc]
                    svc_st["status"] = status
                    svc_st["message"] = msg
                    svc_st["total_ticks"] += 1
                    if status == "UP":
                        svc_st["up_ticks"] += 1
                        svc_st["fp"] += 10.0
                        state["flags"][flag] = {"owner": team_id, "service": svc, "tick": tick}
                        if flag_id:
                            hints = state["attack_data"][svc][host]
                            hints.append(flag_id)
                            state["attack_data"][svc][host] = hints[-FLAG_TTL_TICKS:]

        with STATE_LOCK:
            cutoff = tick - FLAG_TTL_TICKS - 4
            state["flags"] = {k: v for k, v in state["flags"].items() if v["tick"] >= cutoff}

        log_event(f"Round #{tick} checks completed")
        time.sleep(TICK_SECONDS)


def process_flag(team_id, flag_str):
    flag_str = flag_str.strip()
    with STATE_LOCK:
        meta = state["flags"].get(flag_str)
        if not meta:
            return "ERR_INVALID", f"{flag_str}: invalid"
        if meta["owner"] == team_id:
            return "ERR_OWN", f"{flag_str}: own flag"
        if state["tick"] - meta["tick"] > FLAG_TTL_TICKS:
            return "ERR_EXPIRED", f"{flag_str}: expired"
        if flag_str in state["submitted"][team_id]:
            return "ERR_DUPLICATE", f"{flag_str}: duplicate"

        state["submitted"][team_id].add(flag_str)
        victim = meta["owner"]
        svc = meta["service"]
        state["teams"][team_id]["services"][svc]["gained"] += 1
        state["teams"][team_id]["services"][svc]["fp"] += 25.0
        state["teams"][victim]["services"][svc]["lost"] += 1
        state["teams"][victim]["services"][svc]["fp"] = max(
            0.0, state["teams"][victim]["services"][svc]["fp"] - 5.0
        )

    log_event(f"FLAG ACCEPTED: {team_id} captured {svc} from {victim}")
    return "OK", f"{flag_str}: accepted (+25)"


@app.route("/submit", methods=["POST"])
def submit_http():
    token = request.headers.get("X-Team-Token", "")
    data = request.get_json(silent=True) or {}
    if not token:
        token = data.get("token", "")
    team_id = TOKEN_TO_TEAM.get(token)
    if not team_id:
        return jsonify({"error": "invalid X-Team-Token"}), 401

    flags = data.get("flags")
    if flags is None and "flag" in data:
        flags = [data["flag"]]
    if not isinstance(flags, list):
        return jsonify({"error": "provide 'flags' list or 'flag' string"}), 400

    results = []
    for f in flags[:200]:
        st, msg = process_flag(team_id, str(f))
        results.append({"flag": str(f), "status": st, "msg": msg})
    return jsonify({"team": team_id, "results": results})


@app.route("/flags", methods=["PUT"])
def forcad_submit_flags():
    token = request.headers.get("X-Team-Token", "")
    team_id = TOKEN_TO_TEAM.get(token)
    if not team_id:
        return jsonify({"error": "invalid X-Team-Token"}), 401
    flags = request.get_json(silent=True)
    if not isinstance(flags, list):
        return jsonify({"error": "expected JSON list of flags"}), 400
    out = []
    for f in flags[:200]:
        st, msg = process_flag(team_id, str(f))
        out.append({"flag": str(f), "status": st == "OK", "msg": f"[{st}] {msg}"})
    return jsonify(out)


@app.route("/api/client/attack_data/")
@app.route("/api/client/attack_data")
def forcad_attack_data():
    with STATE_LOCK:
        return jsonify({
            svc: {host: list(hints) for host, hints in hosts.items()}
            for svc, hosts in state["attack_data"].items()
        })


@app.route("/api/teams/")
def forcad_teams():
    return jsonify([
        {"id": idx + 1, "name": info["name"], "ip": info["host"]}
        for idx, (_, info) in enumerate(TEAMS.items())
    ])


@app.route("/api/services/")
def forcad_services():
    return jsonify([
        {"id": idx + 1, "name": key, "title": lbl}
        for idx, (key, lbl) in enumerate(SERVICE_META)
    ])


@app.route("/api/scoreboard")
def api_scoreboard():
    now = time.time()
    with STATE_LOCK:
        elapsed = max(0, int(now - state["round_started_at"]))
        progress = min(100, int((elapsed / max(1, TICK_SECONDS)) * 100))
        teams_out = []
        for tid, tdata in state["teams"].items():
            svcs_out = {}
            total_score = 0.0
            for svc_key, _ in SERVICE_META:
                s = tdata["services"][svc_key]
                sla = (s["up_ticks"] / s["total_ticks"] * 100.0) if s["total_ticks"] > 0 else 100.0
                svc_score = round(s["fp"] * (sla / 100.0), 2)
                total_score += svc_score
                svcs_out[svc_key] = {
                    "status": s["status"],
                    "message": s["message"],
                    "sla": round(sla, 1),
                    "gained": s["gained"],
                    "lost": s["lost"],
                    "score": svc_score,
                }
            teams_out.append({
                "id": tid,
                "name": TEAMS[tid]["name"],
                "host": TEAMS[tid]["host"],
                "total": round(total_score, 2),
                "services": svcs_out,
            })
        teams_out.sort(key=lambda x: x["total"], reverse=True)
        return jsonify({
            "tick": state["tick"],
            "tick_seconds": TICK_SECONDS,
            "elapsed": elapsed,
            "progress": progress,
            "services": [{"key": k, "label": lbl} for k, lbl in SERVICE_META],
            "teams": teams_out,
            "events": list(state["events"][:20]),
        })


SCOREBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>DNK / SibCTF Scoreboard</title>
  <style>
    :root {
      --bg: #070a13;
      --panel: rgba(13, 18, 34, 0.88);
      --border: rgba(148, 163, 184, 0.14);
      --text: #e6edf7;
      --muted: #8b9bb4;
      --up-bg: #1c6b3a;
      --up-badge-bg: rgba(34, 197, 94, 0.16);
      --up-badge-fg: #4ade80;
      --corrupt-bg: #7a5916;
      --corrupt-badge-bg: rgba(234, 179, 8, 0.16);
      --corrupt-badge-fg: #facc15;
      --mumble-bg: #8a4314;
      --mumble-badge-bg: rgba(249, 115, 22, 0.16);
      --mumble-badge-fg: #fb923c;
      --down-bg: #7d2222;
      --down-badge-bg: rgba(239, 68, 68, 0.18);
      --down-badge-fg: #f87171;
      --err-bg: #37348f;
      --err-badge-bg: rgba(99, 102, 241, 0.22);
      --err-badge-fg: #818cf8;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
      color: var(--text);
      background-color: var(--bg);
      background-image:
        radial-gradient(1.5px 1.5px at 12% 18%, rgba(255,255,255,0.65), transparent),
        radial-gradient(1px 1px at 28% 72%, rgba(190,220,255,0.55), transparent),
        radial-gradient(2px 2px at 46% 32%, rgba(255,255,255,0.4), transparent),
        radial-gradient(1.5px 1.5px at 78% 14%, rgba(180,210,255,0.65), transparent),
        radial-gradient(1px 1px at 91% 64%, rgba(255,255,255,0.5), transparent),
        radial-gradient(1.5px 1.5px at 64% 85%, rgba(200,225,255,0.45), transparent),
        radial-gradient(circle at 20% 0%, rgba(56, 189, 248, 0.08), transparent 45%),
        radial-gradient(circle at 85% 20%, rgba(99, 102, 241, 0.10), transparent 45%);
      padding: 24px 28px;
    }
    .wrap { max-width: 1460px; margin: 0 auto; }

    .header-card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px 22px;
      margin-bottom: 18px;
      backdrop-filter: blur(8px);
      box-shadow: 0 12px 36px rgba(0, 0, 0, 0.45);
    }
    .header-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 12px;
    }
    .round-info {
      display: flex;
      align-items: baseline;
      gap: 10px;
    }
    .round-label {
      font-size: 12px;
      letter-spacing: 0.12em;
      color: var(--muted);
      font-weight: 600;
    }
    .round-num {
      font-size: 22px;
      font-weight: 800;
      color: #ffffff;
      font-variant-numeric: tabular-nums;
    }
    .elapsed {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 13px;
      color: var(--muted);
    }
    .progress-wrap {
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 12px;
      color: var(--muted);
    }
    .progress-track {
      width: 140px;
      height: 6px;
      background: rgba(148, 163, 184, 0.16);
      border-radius: 999px;
      overflow: hidden;
    }
    .progress-fill {
      height: 100%;
      width: 0%;
      background: linear-gradient(90deg, #34d399, #6ee7b7);
      border-radius: 999px;
      transition: width 0.5s linear;
    }
    .progress-pct {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      min-width: 34px;
      text-align: right;
      color: #cbd5e1;
    }

    .legend-row {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .legend-title {
      font-size: 11px;
      letter-spacing: 0.12em;
      color: var(--muted);
      margin-right: 4px;
      font-weight: 600;
    }
    .pill {
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.05em;
      padding: 4px 10px;
      border-radius: 6px;
      border: 1px solid transparent;
    }
    .pill-UP { background: var(--up-badge-bg); color: var(--up-badge-fg); border-color: rgba(74, 222, 128, 0.25); }
    .pill-CORRUPT { background: var(--corrupt-badge-bg); color: var(--corrupt-badge-fg); border-color: rgba(250, 204, 21, 0.25); }
    .pill-MUMBLE { background: var(--mumble-badge-bg); color: var(--mumble-badge-fg); border-color: rgba(251, 146, 60, 0.25); }
    .pill-DOWN { background: var(--down-badge-bg); color: var(--down-badge-fg); border-color: rgba(248, 113, 113, 0.28); }
    .pill-CHECKER_ERROR { background: var(--err-badge-bg); color: var(--err-badge-fg); border-color: rgba(129, 140, 248, 0.28); }

    .board-card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      overflow: hidden;
      box-shadow: 0 14px 40px rgba(0, 0, 0, 0.5);
    }
    table {
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
    }
    thead th {
      padding: 14px 16px;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.12em;
      color: var(--muted);
      text-transform: uppercase;
      border-bottom: 1px solid var(--border);
      background: rgba(9, 13, 26, 0.92);
    }
    thead th.col-team { width: 220px; text-align: left; }
    thead th.col-svc { text-align: center; }
    thead th.col-score { width: 130px; text-align: right; }

    tbody tr {
      border-bottom: 1px solid rgba(15, 23, 42, 0.9);
    }
    tbody tr:last-child { border-bottom: none; }

    td.team-cell {
      padding: 14px 16px;
      background: rgba(11, 16, 30, 0.95);
      vertical-align: middle;
    }
    .team-inner {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .rank {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
      color: #64748b;
      min-width: 22px;
    }
    .team-name {
      font-size: 14px;
      font-weight: 700;
      color: #f8fafc;
      line-height: 1.25;
    }
    .team-ip {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 11px;
      color: var(--muted);
      margin-top: 2px;
    }

    td.svc-cell {
      padding: 10px 14px;
      vertical-align: middle;
      border-left: 1px solid rgba(7, 10, 19, 0.55);
      border-right: 1px solid rgba(7, 10, 19, 0.55);
      position: relative;
      transition: filter 0.15s ease;
    }
    td.svc-cell:hover { filter: brightness(1.08); }
    td.st-UP { background: var(--up-bg); }
    td.st-CORRUPT { background: var(--corrupt-bg); }
    td.st-MUMBLE { background: var(--mumble-bg); }
    td.st-DOWN { background: var(--down-bg); }
    td.st-CHECKER_ERROR { background: var(--err-bg); }

    .svc-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 6px;
    }
    .svc-score {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 13.5px;
      font-weight: 700;
      color: rgba(255, 255, 255, 0.96);
    }
    .info-dot {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 17px;
      height: 17px;
      border-radius: 50%;
      background: rgba(0, 0, 0, 0.35);
      border: 1px solid rgba(255, 255, 255, 0.25);
      color: rgba(255, 255, 255, 0.85);
      font-size: 11px;
      font-weight: 700;
      font-style: italic;
      cursor: help;
    }
    .svc-bottom {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 11.5px;
      color: rgba(255, 255, 255, 0.82);
    }

    td.score-cell {
      padding: 14px 18px;
      text-align: right;
      background: rgba(11, 16, 30, 0.95);
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 15px;
      font-weight: 800;
      color: #ffffff;
      vertical-align: middle;
    }

    .events-panel {
      margin-top: 18px;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 16px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
      color: #94a3b8;
    }
    .events-title {
      font-family: system-ui, sans-serif;
      font-size: 11px;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--muted);
      margin-bottom: 8px;
      font-weight: 700;
    }
    .events-list { max-height: 140px; overflow-y: auto; line-height: 1.55; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header-card">
      <div class="header-top">
        <div class="round-info">
          <span class="round-label">ROUND</span>
          <span class="round-num" id="round-num">0</span>
          <span class="elapsed" id="elapsed">elapsed: 00:00</span>
        </div>
        <div class="progress-wrap">
          <span>Round progress</span>
          <div class="progress-track"><div class="progress-fill" id="progress-fill"></div></div>
          <span class="progress-pct" id="progress-pct">0%</span>
        </div>
      </div>
      <div class="legend-row">
        <span class="legend-title">STATUS LEGEND</span>
        <span class="pill pill-UP">UP</span>
        <span class="pill pill-CORRUPT">CORRUPT</span>
        <span class="pill pill-MUMBLE">MUMBLE</span>
        <span class="pill pill-DOWN">DOWN</span>
        <span class="pill pill-CHECKER_ERROR">CHECKER_ERROR</span>
      </div>
    </div>

    <div class="board-card">
      <table>
        <thead>
          <tr>
            <th class="col-team">TEAM</th>
            <th class="col-svc">DNK BLACKLINE</th>
            <th class="col-svc">DNK NEWS</th>
            <th class="col-svc">SPACE PIGEON MAIL</th>
            <th class="col-svc">SPACE WEB SITE</th>
            <th class="col-score">SCORE</th>
          </tr>
        </thead>
        <tbody id="board-body"></tbody>
      </table>
    </div>

    <div class="events-panel">
      <div class="events-title">LIVE FEED (HTTP POST /submit | TCP :31337 | Token: team1-token)</div>
      <div class="events-list" id="events-list"></div>
    </div>
  </div>

  <script>
    let lastElapsed = 0;
    let tickSeconds = 45;

    function fmtTime(sec) {
      const m = String(Math.floor(sec / 60)).padStart(2, '0');
      const s = String(sec % 60).padStart(2, '0');
      return `${m}:${s}`;
    }

    function updateTimerUI() {
      document.getElementById('elapsed').textContent = `elapsed: ${fmtTime(lastElapsed)}`;
      const pct = Math.min(100, Math.floor((lastElapsed / Math.max(1, tickSeconds)) * 100));
      document.getElementById('progress-fill').style.width = `${pct}%`;
      document.getElementById('progress-pct').textContent = `${pct}%`;
    }

    function esc(s) {
      return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    async function refreshBoard() {
      try {
        const res = await fetch('/api/scoreboard');
        const data = await res.json();
        document.getElementById('round-num').textContent = data.tick;
        lastElapsed = data.elapsed;
        tickSeconds = data.tick_seconds;
        updateTimerUI();

        const tbody = document.getElementById('board-body');
        const svcKeys = data.services.map(s => s.key);
        tbody.innerHTML = data.teams.map((t, idx) => {
          const cells = svcKeys.map(k => {
            const s = t.services[k];
            const st = s.status || 'UP';
            return `
              <td class="svc-cell st-${esc(st)}">
                <div class="svc-top">
                  <span class="svc-score">${Number(s.score).toFixed(2)}</span>
                  <span class="info-dot" title="${esc(st + ': ' + s.message)}">i</span>
                </div>
                <div class="svc-bottom">
                  <span>SLA: ${Number(s.sla).toFixed(1)}%</span>
                  <span>+${s.gained}/-${s.lost}</span>
                </div>
              </td>`;
          }).join('');

          return `
            <tr>
              <td class="team-cell">
                <div class="team-inner">
                  <span class="rank">#${idx + 1}</span>
                  <div>
                    <div class="team-name">${esc(t.name)}</div>
                    <div class="team-ip">${esc(t.host)}</div>
                  </div>
                </div>
              </td>
              ${cells}
              <td class="score-cell">${Number(t.total).toFixed(2)}</td>
            </tr>`;
        }).join('');

        document.getElementById('events-list').innerHTML = data.events
          .map(e => `<div>${esc(e)}</div>`)
          .join('');
      } catch (err) {
        console.error(err);
      }
    }

    refreshBoard();
    setInterval(refreshBoard, 3000);
    setInterval(() => {
      if (lastElapsed < tickSeconds) lastElapsed += 1;
      updateTimerUI();
    }, 1000);
  </script>
</body>
</html>"""


@app.route("/")
def scoreboard_page():
    return render_template_string(SCOREBOARD_HTML)


class TCPSubmitHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"DNK/SibCTF Submitter. Send TOKEN <token> or flags directly (default team1-token).\n")
        team_id = "team1"
        for raw in self.rfile:
            line = raw.decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            if line.startswith("TOKEN "):
                tok = line.split(" ", 1)[1].strip()
                if tok in TOKEN_TO_TEAM:
                    team_id = TOKEN_TO_TEAM[tok]
                    self.wfile.write(f"AUTH {team_id}\n".encode())
                else:
                    self.wfile.write(b"ERR BAD_TOKEN\n")
                continue
            st, msg = process_flag(team_id, line)
            self.wfile.write(f"{st} {msg}\n".encode())


class ThreadedTCPSubmit(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    threading.Thread(target=checker_loop, daemon=True).start()
    threading.Thread(
        target=lambda: ThreadedTCPSubmit(("0.0.0.0", 31337), TCPSubmitHandler).serve_forever(),
        daemon=True,
    ).start()
    app.run(host="0.0.0.0", port=8080, threaded=True)
