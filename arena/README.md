# A/D Practice Arena (ForcAD + Tulip + ModSecurity + DestructiveFarm)

Локальный тренировочный стенд на реальных боевых инструментах с 4 сервисами (`DNK_news`, `DNK_web`, `SMP`, `DNK_blackLine`).

## Топология (`game_net` 10.60.0.0/16)

| Компонент | IP в `game_net` | Адрес на хосте |
| :--- | :--- | :--- |
| **ForcAD (Scoreboard / API / Flags)** | `10.60.0.10` | `http://127.0.0.1:18080/` (`PUT /flags`, `admin`/`admin`) |
| **ForcAD Celery Checkers** | `10.60.0.11` | `arena/forcad/checkers/*/checker.py` |
| **DestructiveFarm** | `10.60.0.20` | `http://127.0.0.1:18888/` (пароль `1234`) |
| **Tulip (PCAP Analyzer)** | `tulip_internal` | `http://127.0.0.1:13337/` |
| **Team 1 (OurTeam + ModSecurity WAF)** | `10.60.1.10` | `:13000` (`DNK_news`), `:15000/:15001` (`DNK_web`), `:17000` (`SMP`), `:18180/:18181` (`DNK_blackLine`) |
| **Team 2 (EnemyTeam, уязвимая)** | `10.60.2.10` | `:23000`, `:25000/:25001`, `:27000`, `:28080/:28081` |
| **Enemy Bot** | `10.60.2.20` | Атакует `Team 1` (`SMP`) каждые 30 сек |

## Изоляция образов для патчинга
Сервисы Team 1 используют отдельные теги образов (`dnk-news-t1:local`, `dnk-smp-t1:local`, `dnk-blackline-app-t1:local`, `dnk-web-backend-t1:local`), поэтому правка кода и `docker compose up -d --build t1-<service>` патчит только `Team 1`, не трогая `Team 2`.
