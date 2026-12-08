# A/D CTF Toolkit & Practice Arena

Боевой набор для **Attack/Defense CTF** и локальный тренировочный стенд на базе реальных open-source инструментов — без дубликатов, единый стек для боя и тренировок.

## Стек
- **Tulip** (`tulip/`, `OpenAttackDefenseTools/tulip`) — анализ сетевого трафика (TimescaleDB + Go `assembler` + API + React UI) на `http://127.0.0.1:13337/`.
- **DestructiveFarm** (`farm/`, `DestructiveVoice/DestructiveFarm`) — сплойт-фарма с нативным протоколом ForcAD (`ructf_http` -> `PUT /flags`) на `http://127.0.0.1:18888/`.
- **ModSecurity v3 + Nginx WAF** (`waf/`, `owasp/modsecurity-crs:nginx-alpine`) — L7 WAF с кастомными `SecRule` в `waf/rules/*.conf`, горячей перезагрузкой без потери SLA и ротируемым `tcpdump` под Tulip.
- **ForcAD** (`arena/forcad/`, `pomo-mondreganto/ForcAD`) — реальная жюрийная система со скорбордом (`http://127.0.0.1:18080/`), админкой (`/admin/`), Flower (`/flower/`) и чекерами на `checklib`.

---

## 1. Боевой запуск на соревновании (корень репозитория)

```bash
git clone git@github.com:m273ke55/ad_toolkit.git
cd ad_toolkit
cp .env.example .env
# Заполни .env: FARM_SYSTEM_URL, FARM_TEAM_TOKEN, FARM_TEAMS, FARM_FLAG_FORMAT, VM_IP, SERVICES_MAP
docker compose up -d --build
```

- **Tulip UI:** `http://127.0.0.1:13337/`
- **DestructiveFarm UI:** `http://127.0.0.1:18888/` (пароль из `FARM_PASSWORD`, по умолчанию `1234`)
- **Запуск сплойта в DestructiveFarm:**
  ```bash
  python3 farm/client/start_sploit.py -u http://127.0.0.1:18888 sploits/my_sploit.py
  ```
- **Захват трафика с vulnbox для Tulip** (ротация каждые 30 сек в `pcaps/`):
  ```bash
  ssh root@vulnbox "tcpdump -i game -U -G 30 -w /tmp/cap-%Y-%m-%d_%H.%M.%S.pcap 'tcp'"
  # либо включить PCAP_OVER_IP в .env
  ```
- **Опциональный локальный ModSecurity WAF:**
  ```bash
  docker compose --profile waf up -d --build
  ```

---

## 2. Тренировочный стенд (`arena/`)

Локальная арена с 4 реальными сервисами (`DNK_news`, `DNK_web`, `SMP`, `DNK_blackLine`) на 2 команды (`OurTeam 10.60.1.10` с ModSecurity WAF + `EnemyTeam 10.60.2.10` без защиты), реальным **ForcAD**, **Tulip** и **DestructiveFarm**:

```bash
cd arena
docker compose up -d --build
```

### Основные адреса
- **ForcAD Scoreboard:** `http://127.0.0.1:18080/` (Admin: `/admin/`, Flower: `/flower/`, логин/пароль: `admin` / `admin`)
- **ForcAD Attack Data:** `http://127.0.0.1:18080/api/client/attack_data/`
- **DestructiveFarm:** `http://127.0.0.1:18888/` (пароль `1234`, токен `team1-token`)
- **Tulip:** `http://127.0.0.1:13337/` (автоматически читает ротируемые `.pcap` каждые 30 сек из `arena/pcaps/`)

### Полезные команды
- **Применить новые правила ModSecurity без даунтайма:**
  ```bash
  # Редактируешь waf/rules/*.conf, затем:
  docker exec ad_t1_gateway nginx -t && docker exec ad_t1_gateway nginx -s reload
  ```
- **Смотреть срабатывания ModSecurity:**
  ```bash
  docker exec ad_t1_gateway tail -f /var/log/nginx/modsec_audit.log
  ```
- **Запустить тренировочный сплойт против Team 2 через DestructiveFarm:**
  ```bash
  python3 farm/client/start_sploit.py -u http://127.0.0.1:18888 arena/sploits/smp_replay.py
  ```
- **Пересобрать только пропатченный сервис Team 1 (не затрагивая Team 2):**
  ```bash
  cd arena && docker compose up -d --build t1-smp
  ```
- **Остановить стенд:**
  ```bash
  cd arena && docker compose down
  ```
