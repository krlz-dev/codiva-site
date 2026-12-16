#!/usr/bin/env bash
# Respaldo diario de Kaneo (board.codiva.cl).
#
# Corre en el servidor 2 (5.222.97.208). Hace pg_dump en formato custom SIN
# parar Kaneo: pg_dump toma una instantánea transaccional consistente, y esta
# instalación no tiene almacenamiento de archivos (Silo), así que no hay nada
# que desalinear. Si algún día se añade Silo, seguir la guía oficial y parar
# Kaneo durante la copia.
#
# Comprueba que el volcado se puede leer (pg_restore --list) y guarda junto a
# él la configuración y los secretos necesarios para restaurar (AUTH_SECRET y
# la clave de notificaciones; sin ellos, el respaldo no sirve).
#
# La copia fuera de este servidor la trae el servidor principal cada noche
# (scripts/traer-respaldo-kaneo.sh): un respaldo en el mismo disco no protege
# de perder el disco.
#
# Cron (servidor 2):
#   30 3 * * * /root/infra/kaneo/respaldo.sh >> /var/log/kaneo-respaldo.log 2>&1
set -euo pipefail
umask 077

DIR=/root/infra/kaneo
DESTINO=/root/respaldos/kaneo
SELLO=$(date -u +%Y-%m-%dT%H%MZ)
mkdir -p "$DESTINO"
chmod 700 "$DESTINO"
cd "$DIR"

TMP="$DESTINO/.$SELLO"
mkdir -p "$TMP"
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$TMP/database.dump"
# Verificar que el archivo se puede leer, no solo que existe.
docker compose exec -T postgres pg_restore --list < "$TMP/database.dump" > "$TMP/database.contents"
TABLAS=$(grep -c " TABLE DATA " "$TMP/database.contents" || true)
[ "$TABLAS" -gt 0 ] || { echo "$(date -u +%FT%TZ) ERROR: volcado sin datos"; exit 1; }

cp compose.yaml .env "$TMP/"
cp -r secrets "$TMP/secrets"
docker compose images > "$TMP/images.txt"

tar -C "$TMP" -czf "$DESTINO/kaneo-$SELLO.tar.gz" database.dump database.contents compose.yaml .env images.txt secrets
rm -rf "$TMP"
chmod 600 "$DESTINO/kaneo-$SELLO.tar.gz"

find "$DESTINO" -name 'kaneo-*.tar.gz' -mtime +14 -delete
echo "$(date -u +%FT%TZ) respaldo $SELLO: $TABLAS tablas con datos, $(du -h "$DESTINO/kaneo-$SELLO.tar.gz" | cut -f1)"
