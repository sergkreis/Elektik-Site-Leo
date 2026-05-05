# ELTELI / Elektrik Website - Handover

Последнее обновление: 2026-05-02

## Быстрый контекст

ELTELI - двуязычный статический сайт электрика в Magdeburg плюс небольшой FastAPI backend для контактной формы.

Глобальный индекс проектов:

```text
C:\Users\Sergej\Documents\Codex\PROJECTS.md
```

## Пути и репозиторий

Локальный путь:

```text
C:\Users\Sergej\Projects\sites\elteli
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
2026-05-02
Git commit: 92681a8 Fix critical contact form security issues
Deployed to VPS 217.154.156.249 from GitHub main.
Health check passed: /api/health returned {"status":"ok","email_enabled":false,"telegram_enabled":false,"file_log_enabled":true}
```

Что было задеплоено 2026-05-02:

```text
1. frontend/assets/js/main.js
   EN contact form now sends X-Lang header.

2. backend/main.py
   Backend accepts/normalizes lang from X-Lang or form field.
   Backend prefers X-Real-IP from nginx for client IP/rate limit.
   Upload validation now checks image magic bytes instead of trusting client MIME only.

3. deploy/nginx.conf
   X-Forwarded-For changed to $remote_addr.
```

Важно: `deploy/deploy.sh` синхронизирует frontend/backend, но НЕ копирует
`deploy/nginx.conf` в `/etc/nginx/sites-available/elteli`. Если меняется nginx
config, после `git pull` и `deploy.sh` нужно отдельно выполнить:

```bash
cd /srv/Elektrik-Website
cp deploy/nginx.conf /etc/nginx/sites-available/elteli
nginx -t
systemctl reload nginx
```

На деплое 2026-05-02 это было сделано вручную. Проверено, что production nginx
содержит:

```nginx
proxy_set_header X-Forwarded-For   $remote_addr;
```

## SSH доступ к ВМ для Codex

На ВМ добавлен публичный ключ локальной Codex-машины в `/root/.ssh/authorized_keys`:

```text
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILP6GvbOHXF5ql263+j/dPsf5TXffL+igwsFPw4c1jbX sergej@Mega-PC
```

Codex может заходить так:

```powershell
ssh -i $env:USERPROFILE\.ssh\id_ed25519 root@217.154.156.249
```

Важные детали:

```text
Root SSH работает с 2026-05-02.
Пароль не нужен, используется ключ C:\Users\Sergej\.ssh\id_ed25519.
Приватный ключ не выводить и не коммитить.
Перед деплоем проверять git status на сервере.
Если есть незнакомые изменения на ВМ, не затирать их без подтверждения.
```

Полезные read-only команды после входа:

```bash
cd /srv/Elektrik-Website
git status --short --branch
git log --oneline -1
systemctl is-active nginx elteli-backend
curl -fsS http://127.0.0.1/api/health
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
edit locally -> test -> commit -> push -> SSH to VPS as root -> cd /srv/Elektrik-Website -> git pull --ff-only origin main -> bash deploy/deploy.sh
```

Не деплоить без явного разрешения.

## Открытые review findings

### Исправлено 2026-05-02

1. English form submissions were logged/sent as German.

```text
frontend/assets/js/main.js
backend/main.py
```

Статус: исправлено в commit `92681a8`. Frontend отправляет `X-Lang`, backend
также принимает `lang` form field и нормализует язык к `de`/`en`.

2. Rate limit could be bypassed by spoofing `X-Forwarded-For`.

```text
backend/main.py
deploy/nginx.conf
```

Статус: исправлено в commit `92681a8` и применено в production nginx вручную.
Backend предпочитает `X-Real-IP`, nginx ставит `X-Forwarded-For $remote_addr`.

3. Upload validation trusted client-provided MIME type.

```text
backend/main.py
```

Статус: исправлено в commit `92681a8`. Проверяются magic bytes для JPEG, PNG,
GIF, WebP, HEIC/HEIF.

### Еще открыто

1. Telegram notification with images can fail for long messages.

Files:

```text
backend/main.py
backend/telegram_sender.py
```

Причина: у media group caption лимит 1024 символа, а полный contact text используется как caption первой картинки.

Вероятный фикс: отправлять текст отдельным `sendMessage`, затем картинки без caption, либо безопасно обрезать caption.

2. Privacy page mentions Google Maps, but no map embed was found.

Files:

```text
frontend/datenschutz.html
frontend/en/privacy.html
```

Вероятный фикс: удалить/обновить Google Maps section, если карты нет, либо добавить consent-aware map embed.

3. HTML responses miss configured security headers.

File:

```text
deploy/nginx.conf
```

Причина: nested `.html` location содержит собственные `add_header`, поэтому HTML
не наследует server-level CSP/Referrer-Policy/Permissions-Policy.

Вероятный фикс: продублировать нужные headers внутри `.html` location или
перестроить nginx config так, чтобы headers применялись ко всем relevant
locations.

4. Client validation misses required contact channel.

File:

```text
frontend/assets/js/main.js
```

Причина: backend требует email или phone, а frontend проверяет только name,
message и privacy, поэтому пользователь видит generic server error.

Вероятный фикс: добавить frontend validation и локализованные тексты ошибок для
DE/EN.

## Проверки 2026-05-02

Локально перед commit `92681a8`:

```text
python -m compileall backend
FastAPI TestClient:
- EN submission stores "lang": "en"
- spoofed X-Forwarded-For does not override X-Real-IP
- fake PNG with image/png MIME is rejected
- real PNG is accepted
git diff --check
```

После production deploy:

```text
http://217.154.156.249/api/health OK
Live /assets/js/main.js contains X-Lang
nginx active
elteli-backend active
server git status clean on main...origin/main
server commit 92681a8
```

## Следующий шаг

```text
Исправить оставшиеся review findings.
Проверить /api/contact на DE и EN.
Проверить Telegram long-message with images.
Исправить privacy text / Google Maps mismatch.
Исправить missing security headers on HTML responses.
Добавить frontend validation: email или phone required.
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
