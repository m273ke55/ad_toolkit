import os
import re
import time
import socket
import threading
import dpkt
from flask import Flask, jsonify, request, render_template_string

PCAP_PATH = os.environ.get("PCAP_PATH", "/pcaps/traffic.pcap")
JURY_IP = os.environ.get("JURY_IP", "10.60.0.10")
FLAG_REGEX_STR = os.environ.get("FLAG_REGEX", r"[A-Z0-9]{31}=|SibCTF\{[A-Za-z0-9_=-]+\}")
FLAG_RE = re.compile(FLAG_REGEX_STR)


def parse_services_map(raw):
    # Format: "3000:news,5000:web,7000:smp,8080:blackline"
    mapping = {}
    for pair in raw.split(","):
        if ":" in pair:
            p, name = pair.split(":", 1)
            if p.strip().isdigit():
                mapping[int(p.strip())] = name.strip()
    return mapping


PORT_TO_SVC = parse_services_map(os.environ.get("SERVICES_MAP", "3000:service1,5000:service2,7000:service3,8080:service4"))

app = Flask(__name__)
LOCK = threading.Lock()
cache = {"size": -1, "mtime": 0.0, "flows": []}


def parse_pcap(path):
    if not os.path.exists(path):
        return []
    streams = {}
    order = []

    with open(path, "rb") as f:
        try:
            pcap = dpkt.pcap.Reader(f)
        except Exception:
            return []
        for ts, buf in pcap:
            try:
                eth = dpkt.ethernet.Ethernet(buf)
                if not isinstance(eth.data, dpkt.ip.IP):
                    continue
                ip = eth.data
                if not isinstance(ip.data, dpkt.tcp.TCP):
                    continue
                tcp = ip.data
                if not tcp.data:
                    continue
                src_ip = socket.inet_ntoa(ip.src)
                dst_ip = socket.inet_ntoa(ip.dst)
                sport, dport = tcp.sport, tcp.dport

                if dport in PORT_TO_SVC:
                    key = (src_ip, sport, dst_ip, dport)
                    direction = "c2s"
                elif sport in PORT_TO_SVC:
                    key = (dst_ip, dport, src_ip, sport)
                    direction = "s2c"
                else:
                    continue

                if key not in streams:
                    streams[key] = {
                        "id": len(order) + 1,
                        "ts": ts,
                        "src_ip": key[0],
                        "src_port": key[1],
                        "dst_ip": key[2],
                        "dst_port": key[3],
                        "service": PORT_TO_SVC.get(key[3], f"port-{key[3]}"),
                        "chunks": [],
                        "c2s": bytearray(),
                        "s2c": bytearray(),
                    }
                    order.append(key)

                st = streams[key]
                st["ts"] = ts
                data = bytes(tcp.data)
                if direction == "c2s":
                    st["c2s"].extend(data)
                else:
                    st["s2c"].extend(data)
                if st["chunks"] and st["chunks"][-1]["dir"] == direction:
                    st["chunks"][-1]["data"].extend(data)
                else:
                    st["chunks"].append({"dir": direction, "data": bytearray(data)})
            except Exception:
                continue

    flows = []
    for key in reversed(order[-300:]):
        st = streams[key]
        c2s_txt = st["c2s"].decode("utf-8", errors="replace")
        s2c_txt = st["s2c"].decode("utf-8", errors="replace")

        tags = ["CHECKER" if st["src_ip"] == JURY_IP else "EXTERNAL"]
        if FLAG_RE.search(c2s_txt):
            tags.append("FLAG_IN")
        if FLAG_RE.search(s2c_txt):
            tags.append("FLAG_OUT")
        if "403 Forbidden" in s2c_txt or "blocked by WAF" in s2c_txt:
            tags.append("WAF_BLOCK")

        first_line = c2s_txt.splitlines()[0][:100] if c2s_txt else "(no request)"
        status_line = s2c_txt.splitlines()[0][:60] if s2c_txt else ""

        flows.append({
            "id": st["id"],
            "time": time.strftime("%H:%M:%S", time.gmtime(st["ts"])),
            "src_ip": st["src_ip"],
            "src_port": st["src_port"],
            "dst_port": st["dst_port"],
            "service": st["service"],
            "summary": first_line,
            "resp_summary": status_line,
            "tags": tags,
            "size": len(st["c2s"]) + len(st["s2c"]),
            "chunks": [
                {"dir": ch["dir"], "text": ch["data"].decode("utf-8", errors="replace")[:16000]}
                for ch in st["chunks"][:20]
            ],
            "raw_req": c2s_txt[:8000],
        })
    return flows


def refresh_loop():
    while True:
        try:
            if os.path.exists(PCAP_PATH):
                st = os.stat(PCAP_PATH)
                if st.st_size != cache["size"] or st.st_mtime != cache["mtime"]:
                    parsed = parse_pcap(PCAP_PATH)
                    with LOCK:
                        cache["size"] = st.st_size
                        cache["mtime"] = st.st_mtime
                        cache["flows"] = parsed
        except Exception:
            pass
        time.sleep(2)


@app.route("/api/flows")
def api_flows():
    svc = request.args.get("service", "")
    tag = request.args.get("tag", "")
    hide_checker = request.args.get("hide_checker", "0") == "1"
    q = request.args.get("q", "").lower().strip()

    with LOCK:
        items = list(cache["flows"])

    out = []
    for fl in items:
        if svc and fl["service"] != svc:
            continue
        if hide_checker and "CHECKER" in fl["tags"]:
            continue
        if tag and tag not in fl["tags"]:
            continue
        if q:
            hay = (fl["summary"] + " " + fl["resp_summary"] + " " + fl["src_ip"] + " " + " ".join(c["text"] for c in fl["chunks"])).lower()
            if q not in hay:
                continue
        out.append({k: v for k, v in fl.items() if k != "chunks"})
    return jsonify({
        "total": len(out),
        "pcap_bytes": max(0, cache["size"]),
        "services": sorted(set(PORT_TO_SVC.values())),
        "flows": out[:150],
    })


@app.route("/api/flows/<int:flow_id>")
def api_flow_detail(flow_id):
    with LOCK:
        for fl in cache["flows"]:
            if fl["id"] == flow_id:
                return jsonify(fl)
    return jsonify({"error": "not found"}), 404


TULIP_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Tulip Lite — A/D Traffic Analyzer</title>
  <style>
    :root { --bg: #070a13; --panel: #0f1629; --panel2: #161f38; --border: rgba(148,163,184,0.16); --text: #e2e8f0; --muted: #8b9bb4; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: 'Inter', system-ui, sans-serif; background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column; }
    .topbar { display: flex; align-items: center; gap: 10px; padding: 10px 16px; background: var(--panel); border-bottom: 1px solid var(--border); flex-wrap: wrap; }
    .brand { font-weight: 800; color: #f472b6; font-size: 16px; margin-right: 8px; }
    select, input[type=text] { background: var(--panel2); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 10px; font-size: 13px; }
    input[type=text] { width: 240px; }
    label { font-size: 13px; color: var(--muted); display: flex; align-items: center; gap: 5px; cursor: pointer; }
    .meta { margin-left: auto; font-family: monospace; font-size: 12px; color: var(--muted); }
    .main { flex: 1; display: grid; grid-template-columns: 440px 1fr; min-height: 0; }
    .list { border-right: 1px solid var(--border); overflow-y: auto; background: #0b1020; }
    .flow-item { padding: 10px 12px; border-bottom: 1px solid var(--border); cursor: pointer; }
    .flow-item:hover, .flow-item.active { background: #17223d; }
    .flow-head { display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); margin-bottom: 4px; font-family: monospace; }
    .flow-sum { font-family: monospace; font-size: 12.5px; color: #f8fafc; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-bottom: 5px; }
    .tags { display: flex; gap: 5px; flex-wrap: wrap; }
    .tag { font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 4px; letter-spacing: 0.04em; }
    .t-FLAG_OUT { background: rgba(239,68,68,0.22); color: #f87171; border: 1px solid rgba(239,68,68,0.4); }
    .t-FLAG_IN { background: rgba(34,197,94,0.2); color: #4ade80; border: 1px solid rgba(34,197,94,0.35); }
    .t-WAF_BLOCK { background: rgba(245,158,11,0.2); color: #fbbf24; border: 1px solid rgba(245,158,11,0.4); }
    .t-EXTERNAL { background: rgba(244,63,94,0.22); color: #fb7185; border: 1px solid rgba(244,63,94,0.4); }
    .t-CHECKER { background: rgba(148,163,184,0.16); color: #94a3b8; }
    .t-SVC { background: rgba(56,189,248,0.16); color: #38bdf8; }
    .detail { overflow-y: auto; padding: 16px 20px; }
    .detail-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; gap: 10px; flex-wrap: wrap; }
    button { background: #4f46e5; color: #fff; border: none; border-radius: 6px; padding: 7px 12px; font-size: 12.5px; font-weight: 600; cursor: pointer; }
    button:hover { background: #6366f1; }
    .chunk { margin-bottom: 12px; border-radius: 8px; overflow: hidden; border: 1px solid var(--border); }
    .chunk-hdr { padding: 6px 10px; font-size: 11px; font-weight: 700; letter-spacing: 0.06em; }
    .c2s .chunk-hdr { background: rgba(56,189,248,0.18); color: #7dd3fc; }
    .s2c .chunk-hdr { background: rgba(244,114,182,0.18); color: #f9a8d4; }
    pre { margin: 0; padding: 12px; font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 12.5px; white-space: pre-wrap; word-break: break-all; background: #0c1222; color: #e2e8f0; }
    mark { background: #dc2626; color: #fff; padding: 0 2px; border-radius: 3px; }
    .empty { color: var(--muted); padding: 40px; text-align: center; }
  </style>
</head>
<body>
  <div class="topbar">
    <span class="brand">Tulip Lite</span>
    <select id="f-svc" onchange="loadFlows()"><option value="">All Services</option></select>
    <select id="f-tag" onchange="loadFlows()">
      <option value="">All Tags</option>
      <option value="FLAG_OUT">FLAG_OUT</option>
      <option value="WAF_BLOCK">WAF_BLOCK</option>
      <option value="EXTERNAL">EXTERNAL</option>
      <option value="FLAG_IN">FLAG_IN</option>
    </select>
    <input id="f-q" type="text" placeholder="Search payload / URI / flag..." oninput="loadFlows()">
    <label><input id="f-hide" type="checkbox" onchange="loadFlows()"> Hide Checker</label>
    <button onclick="loadFlows()">Refresh</button>
    <span class="meta" id="meta">Loading...</span>
  </div>
  <div class="main">
    <div class="list" id="flow-list"></div>
    <div class="detail" id="flow-detail"><div class="empty">Select a stream on the left.</div></div>
  </div>
  <script>
    let selectedId = null, currentFlow = null, svcsLoaded = false;
    const flagRe = new RegExp({{ flag_re_json|safe }}, 'g');
    function esc(s) { return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
    function highlightFlags(s) { return esc(s).replace(flagRe, '<mark>$&</mark>'); }
    async function loadFlows() {
      const params = new URLSearchParams({
        service: document.getElementById('f-svc').value,
        tag: document.getElementById('f-tag').value,
        hide_checker: document.getElementById('f-hide').checked ? '1' : '0',
        q: document.getElementById('f-q').value,
      });
      const res = await fetch('/api/flows?' + params.toString());
      const data = await res.json();
      if (!svcsLoaded && data.services) {
        svcsLoaded = true;
        const sel = document.getElementById('f-svc');
        data.services.forEach(s => { const o = document.createElement('option'); o.value = s; o.textContent = s; sel.appendChild(o); });
      }
      document.getElementById('meta').textContent = `Flows: ${data.total} | PCAP: ${(data.pcap_bytes/1024).toFixed(1)} KB`;
      document.getElementById('flow-list').innerHTML = data.flows.map(f => `
        <div class="flow-item ${f.id === selectedId ? 'active' : ''}" onclick="openFlow(${f.id})">
          <div class="flow-head"><span>#${f.id} ${f.time} | ${esc(f.src_ip)} -> :${f.dst_port}</span><span>${f.size}B</span></div>
          <div class="flow-sum">${esc(f.summary)}</div>
          <div class="tags"><span class="tag t-SVC">${esc(f.service)}</span>${f.tags.map(t => `<span class="tag t-${esc(t)}">${esc(t)}</span>`).join('')}</div>
        </div>`).join('') || '<div class="empty">No matching streams</div>';
    }
    async function openFlow(id) {
      selectedId = id;
      const res = await fetch('/api/flows/' + id);
      currentFlow = await res.json();
      loadFlows();
      document.getElementById('flow-detail').innerHTML = `
        <div class="detail-bar">
          <div><b>Stream #${currentFlow.id}</b> — <code>${esc(currentFlow.src_ip)}:${currentFlow.src_port} -> :${currentFlow.dst_port}</code> (${esc(currentFlow.service)})</div>
          <button onclick="copyPython()">Copy as Python Replay</button>
        </div>
        ${currentFlow.chunks.map(c => `<div class="chunk ${c.dir}"><div class="chunk-hdr">${c.dir === 'c2s' ? 'CLIENT -> SERVER' : 'SERVER -> CLIENT'}</div><pre>${highlightFlags(c.text)}</pre></div>`).join('')}`;
    }
    function copyPython() {
      if (!currentFlow) return;
      const first = (currentFlow.raw_req || '').split('\\r\\n')[0] || '';
      const parts = first.split(' ');
      const method = (parts[0] || 'GET').toLowerCase();
      const path = parts[1] || '/';
      const script = `#!/usr/bin/env python3\\nimport sys, requests\\ntarget = sys.argv[1]\\nr = requests.${method}(f"http://{target}:${currentFlow.dst_port}${path}", timeout=6)\\nprint(r.text)\\n`;
      navigator.clipboard.writeText(script);
      alert('Python replay copied!');
    }
    loadFlows();
    setInterval(loadFlows, 4000);
  </script>
</body>
</html>"""


@app.route("/")
def index():
    import json
    return render_template_string(TULIP_HTML, flag_re_json=json.dumps(FLAG_REGEX_STR))


if __name__ == "__main__":
    threading.Thread(target=refresh_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=3337, threaded=True)
