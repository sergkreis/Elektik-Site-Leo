# ELTELI / Elektrik Website Handover

Last updated: 2026-04-25

## Project

Static bilingual website for ELTELI, an electrician business in Magdeburg, plus a small FastAPI backend for the contact form.

Local path:

```text
C:\Users\Sergej\Documents\Claude\Projects\Elektrik-Website
```

Important note: this folder is not currently a git repository. Work directly in the local files unless a repo is created later.

GitHub:

```text
https://github.com/sergkreis/Elektik-Site-Leo.git
```

Current live URL:

```text
http://217.154.156.249/
```

VPS:

```text
217.154.156.249
Ubuntu 24.04.4 LTS
```

## Structure

```text
frontend/
  index.html              German homepage
  impressum.html          German legal notice
  datenschutz.html        German privacy policy
  en/index.html           English homepage
  en/imprint.html         English legal notice
  en/privacy.html         English privacy policy
  assets/css/styles.css   site styles
  assets/js/main.js       navigation, reveal effects, contact form submit
  assets/img/             logo, favicon, gallery images

backend/
  main.py                 FastAPI app, /api/health and /api/contact
  config.py               pydantic-settings config from .env
  submission_logger.py    always-on JSONL submission log and attachment storage
  email_sender.py         optional SMTP delivery
  telegram_sender.py      optional Telegram Bot API delivery
  rate_limit.py           in-memory per-IP rate limiter
  requirements.txt
  .env.example

deploy/
  setup.sh                first-time Raspberry Pi setup
  deploy.sh               regular deploy/update script
  nginx.conf              nginx static site + /api proxy
  elteli-backend.service  systemd unit for uvicorn

preview/
  rendered screenshots
```

## Runtime And Deployment

Frontend has no npm or build step. It is plain HTML/CSS/JS.

Backend stack:

```text
FastAPI
uvicorn
python-multipart
pydantic / pydantic-settings
httpx
standard-library smtplib for email
```

Target deployment:

```text
Raspberry Pi Zero 2W
Ubuntu 24.04
nginx serves /var/www/elteli
uvicorn/FastAPI runs from /opt/elteli/backend on 127.0.0.1:8000
```

Production scripts expect:

```text
/var/www/elteli
/opt/elteli/backend
/opt/elteli/backend/.env
systemd service: elteli-backend
```

Server source checkout:

```text
/srv/Elektrik-Website
```

nginx config:

```text
/etc/nginx/sites-available/elteli
```

Last deployment:

```text
2026-04-25
Git commit: 610ed3c Initial ELTELI website
Deployed to VPS 217.154.156.249 from GitHub main.
Health check passed: /api/health returned {"status":"ok","email_enabled":false,"telegram_enabled":false,"file_log_enabled":true}
```

## Local Checks

Python syntax was checked with:

```powershell
python -m compileall backend
```

Result: passed.

Full local backend import was not checked successfully because the current Windows Python environment did not have FastAPI installed:

```text
ModuleNotFoundError: No module named 'fastapi'
```

## Known Review Findings To Fix

1. English form submissions are logged/sent as German.

Location:

```text
frontend/assets/js/main.js
backend/main.py
```

Cause: frontend sends `lang` in `FormData`, but backend reads only the `X-Lang` header.

Likely fix: send the header in fetch:

```js
fetch('/api/contact', {
  method: 'POST',
  body: fd,
  headers: { 'X-Lang': lang }
});
```

or accept `lang` as a FastAPI form field.

2. Rate limit can be bypassed by spoofing `X-Forwarded-For`.

Locations:

```text
backend/main.py
deploy/nginx.conf
```

Cause: nginx uses `$proxy_add_x_forwarded_for`, and backend trusts the first address in the chain.

Likely fix: prefer `X-Real-IP` from nginx, set `X-Forwarded-For $remote_addr`, or otherwise only trust proxy headers from known proxy hops.

3. Telegram notification with images can fail for long messages.

Locations:

```text
backend/main.py
backend/telegram_sender.py
```

Cause: media group caption limit is 1024 chars, but full contact text is used as the first image caption.

Likely fix: send the text as a separate `sendMessage` and then send images without caption, or truncate the media caption safely.

4. Upload validation trusts client-provided MIME type.

Location:

```text
backend/main.py
```

Cause: `UploadFile.content_type` is supplied by the client.

Likely fix: validate magic bytes or use Pillow to verify image files before saving/forwarding.

5. Privacy page mentions Google Maps, but no map embed was found.

Locations:

```text
frontend/datenschutz.html
frontend/en/privacy.html
```

Likely fix: remove/update the Google Maps section if there is no map, or add a consent-aware map embed if the map is intended.

## Useful Commands

Serve frontend locally:

```powershell
cd C:\Users\Sergej\Documents\Claude\Projects\Elektrik-Website\frontend
python -m http.server 5500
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

Production setup:

```bash
sudo bash deploy/setup.sh
sudo bash deploy/deploy.sh
```

Health check:

```bash
curl http://127.0.0.1/api/health
```

## Current Project Index Entry

Project index file:

```text
C:\Users\Sergej\Documents\Codex\PROJECTS.md
```

Future chat starter:

```text
Open C:\Users\Sergej\Documents\Codex\PROJECTS.md and continue ELTELI / Elektrik Website.
```
