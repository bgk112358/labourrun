#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET=/etc/nginx/conf.d/labourrun.conf
BACKUP="/tmp/labourrun.conf.bak.$$"

chmod 600 "$ROOT/certs/labourrun.cn.key"
chmod 644 "$ROOT/certs/labourrun.cn_bundle.pem"

if sudo test -f "$TARGET"; then
  sudo cp "$TARGET" "$BACKUP"
fi

sudo install -m 644 "$ROOT/deploy/host-nginx-labourrun.conf" "$TARGET"

if ! sudo nginx -t; then
  echo "nginx config test failed, restoring previous config" >&2
  if sudo test -f "$BACKUP"; then
    sudo cp "$BACKUP" "$TARGET"
  else
    sudo rm -f "$TARGET"
  fi
  exit 1
fi

sudo systemctl reload nginx
echo "host nginx installed for labourrun.cn / www.labourrun.cn"
