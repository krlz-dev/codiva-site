#!/usr/bin/env bash
# Activa el correo saliente de Kaneo en el servidor 2 sin tocar los demás secretos.
set -euo pipefail
cd /root/infra/kaneo
umask 077
# Las variables SMTP (sin contraseña) se añaden al .env si aún no están.
grep -q '^SMTP_HOST=' .env || sed -n '/^# Correo saliente/,$p' .env.example >> .env
# La contraseña llega por stdin y va a su archivo secreto.
cat > secrets/smtp_password
chmod 644 secrets/smtp_password
docker compose config --quiet
docker compose up -d --force-recreate kaneo
for i in $(seq 1 40); do [ "$(docker inspect -f '{{.State.Health.Status}}' kaneo)" = healthy ] && break; sleep 4; done
docker compose ps --format '{{.Name}} {{.Status}}'
docker logs --since 2m kaneo 2>&1 | grep -iE "smtp|mail|error" | tail -5 || true
