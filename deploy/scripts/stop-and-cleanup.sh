#!/usr/bin/env bash
# Controlled backup & stop procedure (preserves EBS data & evidence; never deletes sole backup!)
set -euo pipefail
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP_DIR="/var/lib/bhoomisetu/backups/${STAMP}"
mkdir -p "$BACKUP_DIR"
sudo -u postgres pg_dump bhoomisetu > "$BACKUP_DIR/db.sql"
tar -czf "$BACKUP_DIR/evidence.tar.gz" -C /var/lib/bhoomisetu evidence
sha256sum "$BACKUP_DIR/db.sql" "$BACKUP_DIR/evidence.tar.gz" > "$BACKUP_DIR/SHA256SUMS"
echo "Coordinated backup written to $BACKUP_DIR"
echo "NOTE: Stopping EC2 halts compute billing only; EBS gp3 (~$1.82/mo) & any unattached EIP (~$3.65/mo) continue until deleted/released."
