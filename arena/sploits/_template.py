#!/usr/bin/env python3
"""
Шаблон сплойта для фармы (ad_arena/sploits/).
Скопируй в файл без ведущего `_`, например `smp_sploit.py`.
IP цели (10.60.2.10) передаётся в sys.argv[1].
Порты на цели:
  3000 - DNK_news
  5000 / 5001 - DNK_web (frontend / backend)
  7000 - SMP (Space Mail Pigeons)
  8080 / 8081 - DNK_blackLine (backend / frontend)
"""
import sys
import requests

target = sys.argv[1]
print(f"Ready to target {target}")
