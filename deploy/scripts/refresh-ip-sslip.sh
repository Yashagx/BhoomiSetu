#!/usr/bin/env bash
# Refresh sslip.io HTTPS hostname & Caddy config after EC2 stop/start public IPv4 change.
set -euo pipefail
TOKEN=$(curl -fsSX PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
PUB_IP=$(curl -fsS -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4)
HOST="${PUB_IP//./-}.sslip.io"
echo "Discovered public IPv4=$PUB_IP -> hostname=$HOST"
cat <<EOF > /etc/caddy/Caddyfile
${HOST} {
    encode gzip
    header {
        X-Content-Type-Options "nosniff"
        X-Frame-Options "DENY"
        Referrer-Policy "strict-origin-when-cross-origin"
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
    }
    handle /api/* {
        reverse_proxy 127.0.0.1:8000
        header Cache-Control "no-store, no-cache, must-revalidate"
    }
    handle {
        root * /opt/bhoomisetu/web/dist
        try_files {path} /index.html
        file_server
    }
}
EOF
sed -i "s|^FRONTEND_ORIGIN=.*|FRONTEND_ORIGIN=https://${HOST}|" /etc/bhoomisetu/hosted.env
systemctl reload caddy
systemctl restart bhoomisetu-api.service
sleep 3
echo "Updated HTTPS endpoint: https://${HOST}/"
curl -sf "https://${HOST}/api/v1/health" && echo ""
