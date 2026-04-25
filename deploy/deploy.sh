#!/usr/bin/env bash
# ============================================================================
# ELTELI — обновление сайта на Raspberry Pi.
# Запускается ПОСЛЕ setup.sh, при каждом обновлении кода.
#
#   sudo bash deploy/deploy.sh
#
# Что делает:
#   1. Копирует frontend/* в /var/www/elteli (rsync --delete).
#   2. Копирует backend/* в /opt/elteli/backend (rsync, без удаления .env).
#   3. Обновляет venv и зависимости.
#   4. Перезапускает elteli-backend.service и перезагружает nginx.
#
# Сохраняет .env на месте — его НЕ перезаписываем.
# ============================================================================

set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Запустите под sudo: sudo bash deploy/deploy.sh" >&2
    exit 1
fi

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
WEB_ROOT="/var/www/elteli"
BACKEND_DIR="/opt/elteli/backend"
VENV_DIR="$BACKEND_DIR/.venv"

echo "Repo:      $REPO_DIR"
echo "Web root:  $WEB_ROOT"
echo "Backend:   $BACKEND_DIR"

# ---- 1. Frontend -----------------------------------------------------------
echo "==> sync frontend -> $WEB_ROOT"
rsync -av --delete \
    --exclude '.DS_Store' \
    --exclude 'Thumbs.db' \
    "$REPO_DIR/frontend/" "$WEB_ROOT/"
chown -R www-data:www-data "$WEB_ROOT"
find "$WEB_ROOT" -type d -exec chmod 0755 {} \;
find "$WEB_ROOT" -type f -exec chmod 0644 {} \;

# ---- 2. Backend ------------------------------------------------------------
echo "==> sync backend -> $BACKEND_DIR (preserving .env, submissions.log, submissions/)"
rsync -av \
    --exclude '.venv/' \
    --exclude '__pycache__/' \
    --exclude '*.pyc' \
    --exclude '.env' \
    --exclude '.env.example' \
    --exclude 'submissions.log' \
    --exclude 'submissions/' \
    "$REPO_DIR/backend/" "$BACKEND_DIR/"
# .env.example копируем отдельно — всегда свежий шаблон, но .env НЕ трогаем.
cp "$REPO_DIR/backend/.env.example" "$BACKEND_DIR/.env.example"
# Убедимся, что папка submissions существует (могла быть не создана, если
# setup.sh гонялся до добавления file-log).
install -d -o elteli -g elteli -m 0750 "$BACKEND_DIR/submissions"
chown -R elteli:elteli "$BACKEND_DIR"
# .env — только владельцу. Если нет, создаём из шаблона — дефолты рабочие,
# форма будет писать в submissions.log. Позже добавите SMTP/Telegram.
if [[ ! -f "$BACKEND_DIR/.env" ]]; then
    echo "==> .env отсутствует — создаём из .env.example (можно запускать без SMTP/Telegram)"
    cp "$BACKEND_DIR/.env.example" "$BACKEND_DIR/.env"
fi
chmod 600 "$BACKEND_DIR/.env"
chown elteli:elteli "$BACKEND_DIR/.env"

# ---- 3. venv + requirements -----------------------------------------------
if [[ ! -d "$VENV_DIR" ]]; then
    echo "==> create venv"
    sudo -u elteli python3 -m venv "$VENV_DIR"
fi

echo "==> pip install -r requirements.txt"
sudo -u elteli "$VENV_DIR/bin/pip" install --upgrade pip --quiet
sudo -u elteli "$VENV_DIR/bin/pip" install -r "$BACKEND_DIR/requirements.txt" --quiet

# ---- 4. Перезапуск сервисов -----------------------------------------------
echo "==> restart elteli-backend"
systemctl restart elteli-backend.service
sleep 2
systemctl is-active --quiet elteli-backend.service || {
    echo "!! Сервис не стартовал. Логи:" >&2
    journalctl -u elteli-backend --no-pager -n 40 >&2
    exit 1
}

echo "==> reload nginx"
nginx -t
systemctl reload nginx

# ---- 5. Health-check ------------------------------------------------------
echo "==> health check"
if curl -fsS http://127.0.0.1/api/health >/dev/null; then
    echo "OK: /api/health отвечает"
else
    echo "!! /api/health не отвечает" >&2
    exit 1
fi

echo
echo "============================================================"
echo "Deploy OK. Сайт доступен по http://<ip-этой-малинки>/"
echo "Логи:  journalctl -u elteli-backend -f"
echo "============================================================"
