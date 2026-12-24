#!/usr/bin/env bash
# Execute as an authorized VPS administrator, on a host running Caddy.
# Dedicated service, separate data directory, no access to LIFE OS.
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo "Run as administrator"; exit 1; }
cd "$(dirname "$0")"
domain="${1:-lifeclub.137-22-146-109.sslip.io}"
[[ "$domain" =~ ^[a-zA-Z0-9.-]+$ ]]
command -v caddy >/dev/null
test -f /etc/caddy/Caddyfile
systemctl is-active --quiet caddy
# Refuse to alter an existing unrelated virtual host or occupied service port.
if grep -Fq "$domain" /etc/caddy/Caddyfile && ! grep -Fxq 'import /etc/caddy/lifeclub-2026-12.caddy' /etc/caddy/Caddyfile; then
  echo "Existing host config: review manually"; exit 1
fi
if ss -ltn | grep -q ':18642 ' && ! systemctl is-active --quiet lifeclub-2026-12; then
  echo "Port occupied"; exit 1
fi
id lifeclub-plan >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin lifeclub-plan
install -d -m 755 /opt/lifeclub-2026-12
install -d -m 700 -o lifeclub-plan -g lifeclub-plan /var/lib/lifeclub-2026-12
install -m 644 server.py seed.json /opt/lifeclub-2026-12/
cat >/etc/systemd/system/lifeclub-2026-12.service <<'UNIT'
[Unit]
Description=Lifeclub shared weekend plan
After=network.target
[Service]
User=lifeclub-plan
Group=lifeclub-plan
WorkingDirectory=/opt/lifeclub-2026-12
Environment=LIFECLUB_DB=/var/lib/lifeclub-2026-12/plan.sqlite3
ExecStart=/usr/bin/python3 /opt/lifeclub-2026-12/server.py
Restart=on-failure
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
PrivateDevices=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
ReadWritePaths=/var/lib/lifeclub-2026-12
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now lifeclub-2026-12
systemctl restart lifeclub-2026-12
for i in {1..20}; do curl -fsS http://127.0.0.1:18642/api/lifeclub-2026-12 >/dev/null && break; sleep 1; done
curl -fsS http://127.0.0.1:18642/api/lifeclub-2026-12 >/dev/null
# Add only a separate Caddy virtual host; leave existing LIFE OS route rules intact.
backup=$(mktemp)
cp /etc/caddy/Caddyfile "$backup"
snippet=/etc/caddy/lifeclub-2026-12.caddy
old=$(mktemp); had=0
if [[ -f "$snippet" ]]; then cp "$snippet" "$old"; had=1; fi
restore() { cp "$backup" /etc/caddy/Caddyfile; if [[ $had = 1 ]]; then cp "$old" "$snippet"; else rm -f "$snippet"; fi; rm -f "$backup" "$old"; }
cat >"$snippet" <<CADDY
$domain {
  @plan path /api/lifeclub-2026-12
  handle @plan {
    reverse_proxy 127.0.0.1:18642
  }
  handle {
    respond "Not found" 404
  }
}
CADDY
if ! grep -Fxq 'import /etc/caddy/lifeclub-2026-12.caddy' /etc/caddy/Caddyfile; then
  printf '\nimport /etc/caddy/lifeclub-2026-12.caddy\n' >> /etc/caddy/Caddyfile
fi
if ! caddy validate --config /etc/caddy/Caddyfile || ! systemctl reload caddy; then restore; exit 1; fi
rm -f "$backup" "$old"
echo "Dedicated server started; verify public HTTPS API"
