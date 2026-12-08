# A/D CTF Toolkit & Practice Arena

Единый репозиторий для **реальных Attack/Defense CTF** и **локальных тренировок**.

## 1. Боевой набор на соревнование (корень репозитория)
- **`farm/`** (`http://127.0.0.1:18888/`) — многопоточная сплойт-фарма с поддержкой **ForcAD (`PUT /flags`)** и JSON (`POST /submit`), дедупликацией флагов и автоподхватом скриптов из `sploits/*.py`.
- **`tulip/`** (`http://127.0.0.1:13337/`) — Tulip Lite: веб-анализатор `.pcap` в реальном времени (`FLAG_IN`, `FLAG_OUT`, `WAF_BLOCK`, `EXTERNAL`, скрытие чекера, поиск и генерация Python-replay в один клик).
- **`waf/`** — заготовка L7 Nginx WAF + `tcpdump` с горячей перезагрузкой правил (`nginx -s reload`) без даунтайма и потери SLA.

### Быстрый старт на соревновании
```bash
git clone git@github.com:m273ke55/ad_toolkit.git
cd ad_toolkit
cp .env.example .env   # впиши JURY_URL, TEAM_TOKEN, TARGETS, FLAG_REGEX, JURY_IP, SERVICES_MAP
docker compose up -d --build
```
- Клади сплойты в `sploits/*.py` (без `_` в начале имени; шаблон — `sploits/_template.py`).
- Пиши трафик с vulnbox в `pcaps/traffic.pcap` (например, `ssh root@vulnbox "tcpdump -i any -U -w - 'tcp'" > pcaps/traffic.pcap`).

---

## 2. Тренировочный A/D-стенд (`arena/`)
Полная локальная копия реального A/D-соревнования с 4 реальными сервисами (`DNK_blackLine`, `DNK_news`, `SMP`, `DNK_web`) на 2 изолированные команды (`10.60.1.10` и `10.60.2.10`), жюри с ForcAD API и тёмным скорбордом, ботом-атакером, L7 Nginx WAF, Tulip Lite и фармой.

### Запуск стенда на новом компьютере
```bash
cd arena
docker compose up -d --build
```

### Адреса после запуска `arena/`
- **Скорборд и ForcAD API:** `http://127.0.0.1:18080/` (`PUT /flags`, `GET /api/client/attack_data/`, TCP `:31337`)
- **Сплойт-фарма:** `http://127.0.0.1:18888/` (скрипты в `arena/sploits/`)
- **Tulip Lite (трафик):** `http://127.0.0.1:13337/`
- **WAF-правила Team 1:** `arena/waf/*.conf` (применение: `docker exec ad_t1_gateway nginx -t && docker exec ad_t1_gateway nginx -s reload`)
- **Сервисы Team 1 (`10.60.1.10`):** `:13000` (`DNK_news`), `:15000/:15001` (`DNK_web`), `:17000` (`SMP`), `:18180/:18181` (`DNK_blackLine`)
- **Остановка стенда:** `docker compose down`
