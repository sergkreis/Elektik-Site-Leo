# ELTELI / Elektrik Website - Handover

Последнее обновление: 2026-05-01

## Быстрый контекст

ELTELI - двуязычный статический сайт электрика в Magdeburg плюс небольшой FastAPI backend для контактной формы.

Глобальный индекс проектов:

```text
C:\Users\Sergej\Documents\Codex\PROJECTS.md
```

## Пути и репозиторий

Локальный путь:

```text
C:\Users\Sergej\Documents\Claude\Projects\Elektrik-Website
```

GitHub:

```text
https://github.com/sergkreis/Elektik-Site-Leo.git
```

Ветка:

```text
main
```

Живой сайт:

```text
http://217.154.156.249/
```

## Технологии

Frontend:

```text
Plain HTML/CSS/JS
Без npm/build step
```

Backend:

```text
FastAPI
uvicorn
python-multipart
pydantic / pydantic-settings
httpx
standard-library smtplib для email
Telegram Bot API notification support
JSONL submission logging
```

## Структура

```text
frontend/
  index.html              немецкая главная
  impressum.html          немецкий Impressum
  datenschutz.html        немецкая privacy policy
  en/index.html           английская главная
  en/imprint.html         английский legal notice
  en/privacy.html         английская privacy policy
  assets/css/styles.css   стили
  assets/js/main.js       навигация, reveal effects, contact form submit
  assets/img/             logo, favicon, gallery images

backend/
  main.py                 FastAPI app, /api/health and /api/contact
  config.py               pydantic-settings config из .env
  submission_logger.py    JSONL submission log и attachment storage
  email_sender.py         optional SMTP delivery
  telegram_sender.py      optional Telegram Bot API delivery
  rate_limit.py           in-memory per-IP rate limiter
  requirements.txt
  .env.example

deploy/
  setup.sh                first-time Raspberry Pi setup
  deploy.sh               regular deploy/update script
  nginx.conf              nginx static site + /api proxy
  elteli-backend.service  systemd unit для uvicorn

preview/
  rendered screenshots
```

## Деплой

Target:

```text
Raspberry Pi Zero 2W
Ubuntu 24.04
VPS/IP: 217.154.156.249
```

Production paths:

```text
Server source checkout: /srv/Elektrik-Website
Web root: /var/www/elteli
Backend: /opt/elteli/backend
Backend .env: /opt/elteli/backend/.env
systemd service: elteli-backend
nginx config: /etc/nginx/sites-available/elteli
FastAPI listens on 127.0.0.1:8000
```

Последний известный деплой:

```text
2026-04-25
Git commit: 610ed3c Initial ELTELI website
Deployed to VPS 217.154.156.249 from GitHub main.
Health check passed: /api/health returned {"status":"ok","email_enabled":false,"telegram_enabled":false,"file_log_enabled":true}
```

## Проверка

Локально frontend:

```powershell
cd C:\Users\Sergej\Documents\Claude\Projects\Elektrik-Website\frontend
python -m http.server 5500
```

Python syntax check:

```powershell
python -m compileall backend
```

На прошлой проверке syntax check прошел.

Полный backend import на Windows не был проверен, потому что в текущем Python environment не был установлен FastAPI:

```text
ModuleNotFoundError: No module named 'fastapi'
```

Backend setup on Linux/Pi:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --port 8000
```

Health check:

```bash
curl http://127.0.0.1/api/health
```

## Deploy command

Production setup/update:

```bash
sudo bash deploy/setup.sh
sudo bash deploy/deploy.sh
```

Обычный production workflow:

```text
edit locally -> test -> commit -> push -> SSH to VPS -> cd /srv/Elektrik-Website -> git pull -> sudo bash deploy/deploy.sh
```

Не деплоить без явного разрешения.

## Открытые review findings

1. English form submissions are logged/sent as German.

Files:

```text
frontend/assets/js/main.js
backend/main.py
```

Причина: frontend отправляет `lang` в `FormData`, backend читает только `X-Lang` header.

Варианты фикса:

```js
fetch('/api/contact', {
  method: 'POST',
  body: fd,
  headers: { 'X-Lang': lang }
});
```

или принимать `lang` как FastAPI form field.

2. Rate limit can be bypassed by spoofing `X-Forwarded-For`.

Files:

```text
backend/main.py
deploy/nginx.conf
```

Причина: nginx использует `$proxy_add_x_forwarded_for`, backend доверяет первому адресу в chain.

Вероятный фикс: предпочитать `X-Real-IP` от nginx, ставить `X-Forwarded-For $remote_addr`, либо доверять proxy headers только от известных proxy hops.

3. Telegram notification with images can fail for long messages.

Files:

```text
backend/main.py
backend/telegram_sender.py
```

Причина: у media group caption лимит 1024 символа, а полный contact text используется как caption первой картинки.

Вероятный фикс: отправлять текст отдельным `sendMessage`, затем картинки без caption, либо безопасно обрезать caption.

4. Upload validation trusts client-provided MIME type.

File:

```text
backend/main.py
```

Причина: `UploadFile.content_type` задается клиентом.

Вероятный фикс: проверять magic bytes или использовать Pillow для валидации изображений перед сохранением/пересылкой.

5. Privacy page mentions Google Maps, but no map embed was found.

Files:

```text
frontend/datenschutz.html
frontend/en/privacy.html
```

Вероятный фикс: удалить/обновить Google Maps section, если карты нет, либо добавить consent-aware map embed.

## Следующий шаг

```text
Исправить review findings.
Проверить /api/contact на DE и EN.
Проверить upload validation и rate limit.
После локальной проверки сделать commit/push и деплоить только после подтверждения.
```

## Запрещено

```text
Не коммитить .env, submissions.log, attachment storage или секреты SMTP/Telegram.
Не деплоить без явного разрешения.
Не обходить GitHub: GitHub main - источник правды.
Не добавлять сторонние tracking/embed элементы без проверки privacy text.
```

## Как продолжать в новом чате

```text
Open C:\Users\Sergej\Documents\Codex\PROJECTS.md and continue ELTELI / Elektrik Website.
Then open this HANDOVER.md before making changes.
```
