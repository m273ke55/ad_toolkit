#!/usr/bin/env python3
"""
Шаблон скрипта под DestructiveFarm (sploits/).
IP цели передаётся в sys.argv[1].
ВАЖНО: DestructiveFarm валидирует скрипт и требует `flush=True` в print(...)!

Запуск:
  python3 farm/client/start_sploit.py -u http://127.0.0.1:18888 --interpreter python3 --attack-period 30 sploits/my_script.py
"""
import sys
import requests

target = sys.argv[1]

# Если жюри отдаёт attack_data (ForcAD):
# hints = requests.get("http://JURY_IP/api/client/attack_data/", timeout=4).json()

r = requests.get(f"http://{target}:8080/", timeout=6)
print(r.text, flush=True)
