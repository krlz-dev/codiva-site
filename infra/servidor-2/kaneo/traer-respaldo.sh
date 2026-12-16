#!/usr/bin/env bash
# Trae al servidor principal los respaldos de Kaneo del servidor 2.
#
# Así el respaldo vive en DOS discos y en dos máquinas, y queda junto al resto
# en /root/respaldos/, que es donde están todos los demás.
#
# Cron (servidor principal, después de que el servidor 2 haga el suyo a las 03:30):
#   0 4 * * * /root/repositories/codiva-site/infra/servidor-2/kaneo/traer-respaldo.sh >> /var/log/kaneo-respaldo.log 2>&1
set -euo pipefail
umask 077
DESTINO=/root/respaldos/kaneo
mkdir -p "$DESTINO"
chmod 700 "$DESTINO"
rsync -a --include='kaneo-*.tar.gz' --exclude='*' \
  -e "ssh -o BatchMode=yes -i /root/.ssh/id_ed25519_srv5222 -o IdentitiesOnly=yes" \
  root@5.222.97.208:/root/respaldos/kaneo/ "$DESTINO/"
find "$DESTINO" -name 'kaneo-*.tar.gz' -mtime +30 -delete
ULTIMO=$(ls -1t "$DESTINO"/kaneo-*.tar.gz 2>/dev/null | head -1)
# Comprobar que el último llegó entero (tar íntegro), no solo que existe.
tar -tzf "$ULTIMO" database.dump >/dev/null
echo "$(date -u +%FT%TZ) traído: $(basename "$ULTIMO") ($(du -h "$ULTIMO" | cut -f1)), $(ls "$DESTINO"/kaneo-*.tar.gz | wc -l) en total"
