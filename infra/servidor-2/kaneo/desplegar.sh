#!/usr/bin/env bash
# Despliegue de Kaneo en el servidor 2. Idempotente: no regenera secretos existentes
# (un AUTH_SECRET nuevo cierra todas las sesiones; una clave de Postgres nueva
# no coincidiría con la base ya inicializada).
set -euo pipefail
umask 077
mkdir -p /root/infra/kaneo /root/infra/edge
cd /root/infra/kaneo

[ -f .env ] || cp .env.example .env
chmod 600 .env

mkdir -p secrets
for s in postgres_password auth_secret notification_key; do
  [ -s "secrets/$s" ] || openssl rand -hex 32 | tr -d '\n' > "secrets/$s"
done
# La guía oficial: directorio 700, archivos legibles por el usuario del contenedor
# (UID 1001 en Kaneo, `postgres` en la base). El 700 del directorio impide que otras
# cuentas del host lleguen a ellos.
chmod 700 secrets
chmod 644 secrets/*

docker compose config --quiet
docker compose pull -q
docker compose up -d
echo "esperando a que esté sano..."
for i in $(seq 1 40); do
  s=$(docker inspect -f '{{.State.Health.Status}}' kaneo 2>/dev/null || echo ?)
  [ "$s" = healthy ] && break
  sleep 5
done
docker compose ps --format 'table {{.Name}}\t{{.Image}}\t{{.Status}}'
curl -fsS http://127.0.0.1:5173/api/health && echo
echo "--- memoria ---"
docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' kaneo kaneo-postgres
free -m | awk '/Mem/{print "RAM disponible: "$7" MB"}'
