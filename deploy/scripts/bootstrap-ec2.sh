#!/usr/bin/env bash
# BhoomiSetu AI — Ubuntu 24.04 ARM64 (t4g.small) Bootstrap Script
# Standard Hosted Processing (NO Bedrock, NO local Qwen3 daemon, NO public Postgres/Uvicorn)
set -euo pipefail

APP_DIR="/opt/bhoomisetu/app"
WEB_DIR="/opt/bhoomisetu/web/dist"
DATA_DIR="/var/lib/bhoomisetu"
ETC_DIR="/etc/bhoomisetu"

sudo apt-get update -y
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
  python3 python3-venv python3-pip \
  postgresql postgresql-client \
  nginx \
  tesseract-ocr tesseract-ocr-eng tesseract-ocr-tam tesseract-ocr-kan \
  tesseract-ocr-mar tesseract-ocr-tel tesseract-ocr-ben \
  libgl1 libglib2.0-0 unzip curl

# Dedicated non-root service account
if ! id -u bhoomisetu >/dev/null 2>&1; then
  sudo useradd --system --home /opt/bhoomisetu --shell /usr/sbin/nologin bhoomisetu
fi

sudo mkdir -p "$APP_DIR" "$WEB_DIR" "$DATA_DIR/evidence" "$DATA_DIR/backups" "$ETC_DIR"
sudo chown -R bhoomisetu:bhoomisetu "$DATA_DIR"

# 2 GB swap safeguard for t4g.small OCR spikes
if [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

# Bounded 72-hour initial validation auto-shutdown (prevents runaway EC2 compute)
sudo systemd-run --on-active=72h --unit=bhoomisetu-72h-autostop /sbin/shutdown -h now || true

echo "Bootstrap base complete. Place release under $APP_DIR, configure $ETC_DIR/hosted.env, run alembic upgrade head, and enable systemd/nginx."
