# A/D CTF Toolkit

Лёгкий боевой набор для Attack/Defense CTF:
- **`farm/`** (`http://127.0.0.1:18888/`) — многопоточная сплойт-фарма с поддержкой ForcAD (`PUT /flags`) и JSON (`POST /submit`), дедупликацией флагов и автоподхватом скриптов из `sploits/*.py`.
- **`tulip/`** (`http://127.0.0.1:13337/`) — веб-анализатор `.pcap`-трафика в реальном времени (`FLAG_IN`, `FLAG_OUT`, `WAF_BLOCK`, `EXTERNAL`, скрытие чекера, поиск и генерация Python-replay в один клик).
- **`waf/`** — заготовка L7 Nginx WAF + `tcpdump` с горячей перезагрузкой правил (`nginx -s reload`) без даунтайма и потери SLA.

## Быстрый старт на соревновании

1. Скопируй конфиг и впиши реальные параметры игры:
   ```bash
   cp .env.example .env
   ```
   Укажи `JURY_URL`, `TEAM_TOKEN`, `TARGETS`, `FLAG_REGEX`, `JURY_IP`, `SERVICES_MAP`.
2. Подними фарму и Tulip Lite:
   ```bash
   docker compose up -d --build
   ```
3. Положи `.pcap` с vulnbox в `pcaps/traffic.pcap` (или пиши напрямую через `ssh root@vulnbox "tcpdump -i any -U -w - 'port 3000 or port 7000'" > pcaps/traffic.pcap`).
4. Клади сплойты в `sploits/*.py` (без `_` в начале имени; шаблон — `sploits/_template.py`).
5. Для развёртывания WAF на vulnbox настрой `waf/nginx.conf` + `waf/rules/*.conf` и применяй правила на лету:
   ```bash
   docker exec ad_waf nginx -t && docker exec ad_waf nginx -s reload
   ```
