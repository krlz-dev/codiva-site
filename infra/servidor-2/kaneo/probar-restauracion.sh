#!/usr/bin/env bash
# Ensayo de restauración del último respaldo de Kaneo en una base AISLADA.
# Nunca toca la base en producción: crea un contenedor temporal sin volumen
# persistente, restaura, cuenta filas y lo borra.
#
#   bash probar-restauracion.sh [archivo.tar.gz]
set -euo pipefail
ARCH=${1:-$(ls -1t /root/respaldos/kaneo/kaneo-*.tar.gz | head -1)}
T=$(mktemp -d); trap 'docker rm -f kaneo-restore-prueba >/dev/null 2>&1; rm -rf "$T"' EXIT
tar -xzf "$ARCH" -C "$T" database.dump
CLAVE=$(openssl rand -hex 16)
docker run -d --name kaneo-restore-prueba -e POSTGRES_USER=kaneo -e POSTGRES_DB=kaneo \
  -e POSTGRES_PASSWORD="$CLAVE" postgres:16-alpine >/dev/null
for i in $(seq 1 30); do docker exec kaneo-restore-prueba pg_isready -U kaneo -d kaneo -q && break; sleep 2; done
sleep 2
docker exec -i kaneo-restore-prueba pg_restore -U kaneo -d kaneo --no-owner --no-privileges --exit-on-error < "$T/database.dump"
docker exec kaneo-restore-prueba psql -U kaneo -d kaneo -At -F' ' -c \
  "SELECT 'usuarios', count(*) FROM \"user\" UNION ALL SELECT 'proyectos', count(*) FROM project UNION ALL SELECT 'tareas', count(*) FROM task UNION ALL SELECT 'comentarios', count(*) FROM activity WHERE type = 'comment';" 2>&1 \
  | sed 's/^/  restaurado: /'
echo "  ✓ $(basename "$ARCH") se restaura completo en una base vacía"
