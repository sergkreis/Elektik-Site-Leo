# ELTELI — сайт-визитка электромонтажной фирмы

Небольшой двуязычный (DE/EN) сайт для ELTELI из Магдебурга. Разворачивается
на Raspberry Pi Zero 2W под Ubuntu 24.04. Фронт — статический HTML/CSS/JS,
бэк — FastAPI для обработки формы обратной связи.

**Каналы уведомлений** (в порядке настройки):

1. **Файловый лог** — всегда включён. Заявки падают в
   `/opt/elteli/backend/submissions.log` (JSONL), картинки — в
   `submissions/<id>/`. Можно запускать сайт без email/Telegram: заявки
   не потеряются, просто смотрите файл.
2. **Email (SMTP)** — опционально, настраивается позже в `.env`.
3. **Telegram** — опционально, настраивается позже в `.env`.

## Структура репозитория

```
Elektrik-Website/
├── frontend/               # Статика — отдаётся nginx'ом
│   ├── index.html          # DE главная
│   ├── impressum.html
│   ├── datenschutz.html
│   ├── en/
│   │   ├── index.html      # EN главная
│   │   ├── imprint.html
│   │   └── privacy.html
│   └── assets/
│       ├── css/styles.css
│       ├── js/main.js
│       └── img/{logo.jpg, favicon.png}
│
├── backend/                # FastAPI-приложение
│   ├── main.py             # /api/health, /api/contact
│   ├── config.py           # pydantic-settings, читает .env
│   ├── rate_limit.py
│   ├── submission_logger.py  # файл-лог (всегда-on)
│   ├── email_sender.py     # SMTP (опционально)
│   ├── telegram_sender.py  # Telegram Bot API (опционально)
│   ├── requirements.txt
│   └── .env.example        # шаблон конфига
│
└── deploy/
    ├── nginx.conf          # /etc/nginx/sites-available/elteli
    ├── elteli-backend.service  # systemd unit
    ├── setup.sh            # первичная установка (1 раз)
    └── deploy.sh           # обновление кода
```

## Локальная разработка

**Фронт.** Откройте `frontend/index.html` в браузере — работает, кроме отправки
формы (она стучится на `/api/contact`, которого без бэка нет).

Быстрый локальный сервер:
```bash
cd frontend
python3 -m http.server 5500
# открыть http://127.0.0.1:5500/
```

**Бэк.** Нужен Python 3.11+.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# отредактируйте .env (см. раздел "Подготовка учёток" ниже)
uvicorn main:app --reload --port 8000
```

Health-check:
```bash
curl http://127.0.0.1:8000/api/health
# {"status":"ok",...}
```

Чтобы локально фронт стучался на локальный бэк, в `.env` укажите:
```
CORS_ALLOW_ORIGINS=http://localhost:5500,http://127.0.0.1:5500
```

## Как смотреть заявки (когда email/Telegram ещё не настроены)

На малинке:
```bash
# последние 10 заявок
sudo tail -n 10 /opt/elteli/backend/submissions.log

# красиво, с полями
sudo tail -n 5 /opt/elteli/backend/submissions.log | jq .

# прицепленные картинки
sudo ls -la /opt/elteli/backend/submissions/
```

Формат — одна строка = одна заявка (JSON):
```json
{"id":"20260423-141732-a3f1","ts":"2026-04-23T14:17:32+00:00",
 "name":"Max","email":"max@example.com","phone":"",
 "message":"Brauche Elektriker","lang":"de","client_ip":"1.2.3.4",
 "attachments":["photo1.jpg"],"attachments_dir":"submissions/20260423-141732-a3f1"}
```

Файл пишется от имени `elteli:elteli`, права `0640`. Доступ только из-под
`sudo`. На git никогда не попадает — `deploy.sh` его бережёт.

## Подготовка учёток (нужно только когда добавляете email/Telegram)

### 1. Gmail App Password (для отправки писем)

Этот шаг **опционален** — без него всё равно работает, заявки пишутся в
`submissions.log`. Если хотите, чтобы они ещё и приходили на почту:

ELTELI-ящик `elteli.md@gmail.com` должен иметь включённую 2FA. Дальше:

1. Откройте https://myaccount.google.com/apppasswords
2. Создайте app password с названием "ELTELI Website".
3. Впишите в `/opt/elteli/backend/.env`:
   ```
   SMTP_USER=elteli.md@gmail.com
   SMTP_PASSWORD=xxxx xxxx xxxx xxxx   ← 16-значный app-password
   ```
4. `sudo systemctl restart elteli-backend` — новые заявки пойдут и в почту.

**Не используйте** обычный пароль от Gmail — не работает без OAuth.

### 2. Telegram-бот (для уведомлений)

Тоже **опционален**. Если хотите ещё и в Telegram:

1. В Telegram найдите **@BotFather**, отправьте `/newbot`.
2. Придумайте имя и username (должен заканчиваться на `bot`).
3. BotFather пришлёт токен вида `1234567890:AAH...` — это `TELEGRAM_BOT_TOKEN`.
4. Отправьте своему боту `/start`.
5. Узнайте свой numeric chat_id: напишите **@userinfobot**, он ответит вашим ID.
6. Впишите в `.env`:
   ```
   TELEGRAM_BOT_TOKEN=...
   TELEGRAM_CHAT_ID=...
   ```
7. `sudo systemctl restart elteli-backend`.

Хотите уведомлять **группу**? Создайте группу, добавьте туда бота,
отправьте в группе `/start@your_bot`. chat_id группы — отрицательное число
(начинается с `-100...`) — его можно узнать тем же @userinfobot, переслав
в него любое сообщение из группы.

## Первичная установка на Pi

Предполагается: Ubuntu 24.04 на Pi, у вас есть SSH-доступ под вашим
пользователем, установлен sudo.

```bash
# 1. Скопируйте репозиторий на малинку (любым удобным способом):
#    с локальной машины: rsync -av --exclude '.venv' --exclude '__pycache__' \
#                              ./Elektrik-Website/ pi@<ip>:/home/pi/Elektrik-Website/
#    или: git clone <ваш-репо> /home/pi/Elektrik-Website

# 2. На малинке:
cd /home/pi/Elektrik-Website
sudo bash deploy/setup.sh
```

`setup.sh`:
- ставит nginx, python3-venv, certbot, ufw, rsync;
- создаёт системного пользователя `elteli`;
- готовит `/opt/elteli/backend` и `/var/www/elteli`;
- копирует nginx-конфиг и systemd-юнит;
- открывает фаервол (SSH + Nginx Full).

Всё, теперь сразу деплойте — `.env` создастся автоматически из шаблона,
заявки будут падать в `submissions.log`:

```bash
sudo bash deploy/deploy.sh
```

Проверьте:
```bash
curl http://127.0.0.1/api/health
# С другого компьютера в той же сети:
curl http://<ip-малинки>/
```

## Регулярные обновления

Обновили код в репозитории → скинули на малинку → запустили `deploy.sh`:

```bash
# На вашей машине — скопировать обновления:
rsync -av --exclude '.venv' --exclude '__pycache__' --exclude '.env' \
    ./Elektrik-Website/ pi@<ip>:/home/pi/Elektrik-Website/

# На малинке:
ssh pi@<ip>
cd /home/pi/Elektrik-Website
sudo bash deploy/deploy.sh
```

`deploy.sh`:
- rsync `frontend/` → `/var/www/elteli/` (с `--delete`);
- rsync `backend/` → `/opt/elteli/backend/` (`.env` сохраняется);
- обновляет venv и зависимости;
- перезапускает `elteli-backend.service`, перезагружает nginx;
- проверяет `/api/health`.

## Домен + HTTPS

Когда купите домен и направите A-запись на IP малинки:

1. В `/etc/nginx/sites-available/elteli` замените `server_name _;`
   на реальный: `server_name eltelielektriker.de www.eltelielektriker.de;`.
2. Перечитайте nginx: `sudo nginx -t && sudo systemctl reload nginx`.
3. Выпустите сертификат:
   ```bash
   sudo certbot --nginx -d eltelielektriker.de -d www.eltelielektriker.de
   ```
   certbot сам допишет SSL-конфиг в nginx.
4. Автообновление certbot'а уже настроено systemd-таймером
   (`systemctl list-timers | grep certbot`).
5. (Опционально) раскомментируйте HSTS-заголовок в nginx-конфиге.

## Проверка и отладка

```bash
# Статус бэка
sudo systemctl status elteli-backend
sudo journalctl -u elteli-backend -f

# Статус nginx
sudo systemctl status nginx
sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log

# Проверить форму вручную
curl -X POST http://127.0.0.1/api/contact \
  -F "name=Тест" \
  -F "email=test@example.com" \
  -F "message=это проверка" \
  -F "privacy=on"
```

## Содержимое и контент

- **Услуги и цены** — `frontend/index.html` (и `frontend/en/index.html`) в
  секции `#services`. Цены берутся из старого Vercel-сайта.
- **Часы работы** — `frontend/index.html` в секции `#contact`.
- **Impressum** — `frontend/impressum.html`. Данные: Leonid Ignatov,
  USt-IdNr. DE454934329, HWK Magdeburg.
- **Datenschutz** — `frontend/datenschutz.html`. Покрывает серверные логи,
  форму (email+Telegram), Google Maps, Google Fonts, WhatsApp.

Поменять услугу или цену = поправить HTML в двух местах (`index.html` и
`en/index.html`) и запустить `deploy.sh`. Всё.

## Безопасность

- Бэкенд слушает **только** на `127.0.0.1:8000` — наружу не смотрит, ходит
  только через nginx.
- Конфиг с секретами — `/opt/elteli/backend/.env`, режим `0600`, владелец
  `elteli:elteli`.
- Rate-limit: 5 отправок формы с одного IP в час (настраивается в `.env`).
- Honeypot-поле в форме — боты, заполнившие скрытое поле `website`,
  получают фейковый 200 и в реальности не отправляют уведомление.
- systemd-юнит с `MemoryMax=200M` — не съест всю память на Pi Zero 2W.

## Стек

Фронт: статический HTML + CSS (собственные design tokens) + vanilla JS.
Никакого npm, никакого билд-шага. Inter с Google Fonts.

Бэк: FastAPI 0.115, uvicorn, pydantic-settings, httpx. Почта — стандартная
библиотека (`smtplib`).

HTTP: nginx (serve static + reverse proxy `/api/*`). TLS — Let's Encrypt.

## Лицензия

Контент сайта — собственность ELTELI. Код — личный.
