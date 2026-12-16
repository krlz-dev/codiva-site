# Servidor 2 — 5.222.97.208

Segundo VPS de Codiva (Hetzner Helsinki, Ubuntu 26.04, 1 vCPU, 2 GB RAM + 2 GB swap, 38 GB).
Mismo patrón que el servidor principal (`infra/edge`): un Caddy en red host es el
único proceso en :80/:443 y cada servicio publica su puerto **solo en 127.0.0.1**.

```text
Internet :80/:443
   └─ codiva-edge (Caddy, HTTPS automático)
        └─ board.codiva.cl → 127.0.0.1:5173 (Kaneo)
```

| Ruta en el servidor | En este repo | Qué es |
|---|---|---|
| `/root/infra/edge` | `servidor-2/edge` | Caddy de borde |
| `/root/infra/kaneo` | `servidor-2/kaneo` | Kaneo + PostgreSQL |

Acceso: `ssh srv5222` desde el servidor principal (llave `~/.ssh/id_ed25519_srv5222`).

## Base del sistema

- Docker 29 + Compose v5, con logs limitados a 10 MB × 3 por contenedor (`/etc/docker/daemon.json`).
- ufw: solo 22, 80 y 443. **Docker se salta ufw**: nunca publicar `"PUERTO:PUERTO"`, siempre `"127.0.0.1:PUERTO:PUERTO"`.
- fail2ban en SSH (5 intentos → 1 h), actualizaciones de seguridad automáticas.

## Añadir un servicio

1. Carpeta `servidor-2/<servicio>/` con `compose.yaml`, puerto en `127.0.0.1`, `restart: unless-stopped` y `mem_limit`.
2. Bloque en `servidor-2/edge/Caddyfile`, `caddy validate` y `docker compose up -d` en `/root/infra/edge`.
3. **Después** el DNS (Hostinger, zona `codiva.cl`): respaldar la zona y crear un `A` → `5.222.97.208` con `overwrite:false`.
4. Respaldo en `/root/respaldos/<servicio>/`, traído al servidor principal.

La RAM es el recurso escaso: Kaneo ocupa ~250 MB y queda ~1,2 GB libre.
