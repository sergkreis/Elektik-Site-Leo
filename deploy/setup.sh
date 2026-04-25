#!/usr/bin/env bash
# ============================================================================
# ELTELI — первичная установка на Raspberry Pi (Ubuntu 24.04).
# Запускается ОДИН РАЗ, вручную, под sudo.
#
#   sudo bash deploy/setup.sh
#
# Что делает:
#   1. Ставит системные пакеты: nginx, python3-venv, certbot, ufw, rsync.
#   2. Создаёт системного пользователя "elteli".
#   3. Готовит каталоги /opt/elteli/backend и /var/www/elteli.
#   4. Ставит nginx-конфиг и systemd-юнит.
#   5. Открывает фаервол (80, 443, 22).
#
# Что НЕ делает (сделайте потом вручную):
#   - Не копирует код (это делает deploy.sh).
#   - Не создаёт .env (сами отредактируйте по шаблону backend/.env.example).
#   - Не выпускает SSL-сертификат (после привязки домена: certbot --nginx).
# ============================================================================

set -euo pipefail

# ---- Проверки --------------------------------------------------------------
if [[ $EUID -ne 0 ]]; then
    echo "Запустите под sudo: sudo bash deploy/setup.sh" >&2
    exit 1
fi

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
echo "Repo dir: $REPO_DIR"

# ---- 1. Системные пакеты ---------------------------------------------------
echo "==> apt update + install"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y --no-install-recommends \
    nginx \
    python3 \
    python3-venv \
    python3-pip \
    certbot \
    python3-certbot-nginx \
    ufw \
    rsync \
    ca-certificates \
    curl

# ---- 2. Пользователь elteli -----------------------------------------------
if ! id -u elteli >/dev/null 2>&1; then
    echo "==> create user 'elteli'"
    useradd --system --home-dir /opt/elteli --shell /usr/sbin/nologin elteli
else
    echo "==> user 'elteli' exists"
fi

# ---- 3. Каталоги -----------------------------------------------------------
echo "==> create /opt/elteli/backend, /var/www/elteli, /var/www/certbot"
install -d -o elteli -g elteli -m 0755 /opt/elteli
install -d -o elteli -g elteli -m 0755 /opt/elteli/backend
# Папка для сохранённых заявок — записи туда идут от имени elteli.
install -d -o elteli -g elteli -m 0750 /opt/elteli/backend/submissions
install -d -o www-data -g www-data -m 0755 /var/www/elteli
install -d -o www-data -g www-data -m 0755 /var/www/certbot

# ---- 4. nginx --------------------------------------------------------------
echo "==> nginx config"
cp "$REPO_DIR/deploy/nginx.conf" /etc/nginx/sites-available/elteli
ln -sf /etc/nginx/sites-available/elteli /etc/nginx/sites-enabled/elteli
# Уберём дефолтный сайт, если есть.
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx || systemctl start nginx

# ---- 5. systemd unit -------------------------------------------------------
echo "==> systemd unit"
cp "$REPO_DIR/deploy/elteli-backend.service" /etc/systemd/system/elteli-backend.service
systemctl daemon-reload
# Сам сервис стартуем только после deploy.sh — сейчас ещё нет кода и .env.
# Но включим автозапуск.
systemctl enable elteli-backend.service || true

# ---- 6. ufw ---------------------------------------------------------------
echo "==> ufw (firewall)"
ufw allow OpenSSH >/dev/null || true
ufw allow 'Nginx Full' >/dev/null || true
# --force, чтобы ufw не спрашивал подтверждения.
yes | ufw enable >/dev/null || true
ufw status verbose || true

# ---- 7. Подсказки -------------------------------------------------------
cat <<EOF

============================================================================
ГОТОВО. Дальше:

  1. Скопируйте .env:
       sudo -u elteli cp $REPO_DIR/backend/.env.example /opt/elteli/backend/.env
       sudo chmod 600 /opt/elteli/backend/.env
       sudo nano /opt/elteli/backend/.env
     Заполните SMTP_* и TELEGRAM_* значения.

  2. Задеплойте код:
       sudo bash deploy/deploy.sh

  3. Проверьте:
       curl http://127.0.0.1/api/health
       journalctl -u elteli-backend -f

  4. (Позже, после привязки домена и DNS A-записи на IP этой малинки)
     Выпустите SSL-сертификат:
       sudo certbot --nginx -d eltelielektriker.de -d www.eltelielektriker.de
     И раскомментируйте HTTPS-секции в /etc/nginx/sites-available/elteli,
     либо позвольте certbot сделать это автоматически.
============================================================================
EOF
