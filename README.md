# A/D CTF Battle Toolkit

Лёгкий боевой набор для быстрого развёртывания на **Attack/Defense CTF** (без тренировочных сервисов и жюри; локальная тренировочная арена вынесена в отдельный репозиторий `ad_arena`).

## Состав
- **Tulip (`tulip/`, `OpenAttackDefenseTools/tulip`)** — анализ сетевого трафика (TimescaleDB + Go `assembler` + API + React UI) на `http://127.0.0.1:13337/`.
- **DestructiveFarm (`farm/`, `DestructiveVoice/DestructiveFarm`)** — сплойт-фарма с поддержкой ForcAD (`ructf_http` → `PUT /flags`, `forcad_tcp`, `ructf_tcp`, `volgactf`) на `http://127.0.0.1:18888/`.
- **ModSecurity v3 + Nginx WAF (`waf/`, `owasp/modsecurity-crs:nginx-alpine`)** — L7 WAF с кастомными `SecRule` в `waf/rules/*.conf`, горячей перезагрузкой без потери SLA и ротируемым `tcpdump` под Tulip.

## Быстрый старт на соревновании
```bash
git clone git@github.com:m273ke55/ad_toolkit.git
cd ad_toolkit
cp .env.example .env
# Заполни .env: FARM_SYSTEM_URL, FARM_TEAM_TOKEN, FARM_TEAMS, FARM_FLAG_FORMAT, VM_IP, SERVICES_MAP
docker compose up -d --build
```

- **Tulip UI:** `http://127.0.0.1:13337/`
- **DestructiveFarm UI:** `http://127.0.0.1:18888/` (пароль из `FARM_PASSWORD`, по умолчанию `1234`)
- **Запуск скрипта в DestructiveFarm** (обязательно с `print(..., flush=True)`):
  ```bash
  python3 farm/client/start_sploit.py -u http://127.0.0.1:18888 --interpreter python3 --attack-period 30 sploits/my_sploit.py
  ```
- **Захват трафика с vulnbox для Tulip** (ротация каждые 30 сек в `pcaps/`, либо `PCAP_OVER_IP` в `.env`):
  ```bash
  ssh root@vulnbox "tcpdump -i game -U -G 30 -w /tmp/cap-%Y-%m-%d_%H.%M.%S.pcap 'tcp'"
  ```
- **Опциональный локальный ModSecurity WAF:**
  ```bash
  docker compose --profile waf up -d --build
  # Перезагрузка правил без даунтайма:
  docker exec ad_waf nginx -t && docker exec ad_waf nginx -s reload
  ```
