# Kaneo — board.codiva.cl

Gestor de proyectos e incidencias ([usekaneo/kaneo](https://github.com/usekaneo/kaneo)), en el servidor 2.
Basado en la [guía oficial de Docker Compose](https://kaneo.app/docs/core/installation/docker-compose).

| | |
|---|---|
| URL | https://board.codiva.cl |
| Versión | `2.53.0` (fijada en `.env`, `KANEO_IMAGE_TAG`) |
| Contenedores | `kaneo` (web + API, puerto `127.0.0.1:5173`), `kaneo-postgres` (PostgreSQL 16, sin puerto publicado) |
| Datos | volumen `kaneo_postgres_data` |
| Secretos | `secrets/` (no versionado): `postgres_password`, `auth_secret`, `notification_key`, `smtp_password` |
| Cuentas | Carlos (`inf.carlos89@gmail.com`, administrador de la instancia) y Marina (invitada como admin del espacio **Codiva**) |
| Administrador | `inf.carlos89@gmail.com`; clave en `/root/.secrets/kaneo-admin.env` del servidor principal |
| Memoria | ~210 MB Kaneo + ~40 MB Postgres (límites 768 / 256 MB) |

## Decisiones

- **Registro público cerrado** (`DISABLE_REGISTRATION`, `DISABLE_GUEST_ACCESS`): las cuentas se crean por invitación desde *Invite people*. La pantalla de entrada lo dice: «Accounts here are invite-only».
- **Secretos en archivos** (`*_FILE`), como recomienda la guía, y no en `.env`. **No regenerarlos**: un `AUTH_SECRET` nuevo cierra todas las sesiones e invalida tokens; una clave de Postgres nueva ya no coincide con la base.
- **`TRUSTED_PROXIES`** incluye la puerta de enlace de la red (`172.30.50.1`, subred fija). Sin eso Kaneo ve a todos los usuarios con la misma IP y el límite de intentos los mezcla. Verificado: la sesión registra la IP real del cliente.
- **Sin almacenamiento de archivos (Silo)**: no se pueden adjuntar archivos ni imágenes a las tareas. Añadirlo cuesta otro contenedor y un subdominio; se hará si hace falta.
- **Correo saliente** desde `contactos@codiva.cl` (Hostinger), con la contraseña en `secrets/smtp_password`. **Puerto 587 + STARTTLS**: Hetzner bloquea la salida por 465 y 25. Con correo activo salen invitaciones, recuperación de contraseña y notificaciones. Se mantiene el login con contraseña (`DISABLE_EMAIL_OTP_SIGN_IN=true`). Prueba de login: `python3 probar-smtp.py`.
- Imagen **fijada**, no `latest`: un `pull` no actualiza solo.

## API y MCP

- **API REST**: `https://board.codiva.cl/api`, documentada en `/api/openapi`. Autenticación con API key (*Settings → Account → API Keys*) en la cabecera `x-api-key`.
- **MCP**: `https://board.codiva.cl/api/mcp` (HTTP). El cliente (Claude, Cursor…) abre el navegador, se entra en Kaneo y se aprueba el acceso (OAuth 2.1 + PKCE). **No acepta API keys**: solo tokens de sesión emitidos por ese OAuth. Para clientes stdio: `npx -y @kaneo/mcp install --api-url https://board.codiva.cl`.
- Caddy sin búfer (`flush_interval -1`) para que las respuestas en streaming del MCP lleguen al momento.

## Respaldos

| Dónde | Cuándo | Qué |
|---|---|---|
| Servidor 2, `/root/respaldos/kaneo/` | 03:30 UTC diario, 14 días | `respaldo.sh`: `pg_dump` custom verificado con `pg_restore --list`, más `compose.yaml`, `.env` y `secrets/` |
| Servidor principal, `/root/respaldos/kaneo/` | 04:00 UTC diario, 30 días | `traer-respaldo.sh` (rsync por SSH), comprueba que el `.tar.gz` está íntegro |

El respaldo incluye los secretos: sin `auth_secret` y `notification_key`, la restauración no sirve. Por eso el directorio y los archivos son `700`/`600`.

**Ensayo de restauración** (base aislada, no toca producción):

```bash
ssh srv5222 'bash /root/infra/kaneo/probar-restauracion.sh'
```

## Operación

```bash
ssh srv5222
cd /root/infra/kaneo
docker compose ps
docker compose logs --tail=100 kaneo
```

**Actualizar:** leer las [notas de versión](https://github.com/usekaneo/kaneo/releases), hacer un respaldo, cambiar `KANEO_IMAGE_TAG` en `.env` y `docker compose up -d`. Las migraciones de la base corren al arrancar.

**Desplegar desde cero** (idempotente, no pisa secretos existentes): copiar esta carpeta a `/root/infra/kaneo` y `bash desplegar.sh`.

## Validación

```bash
python3 probar-kaneo.py                  # HTTPS, auth, proyectos, incidencias, API key y MCP
python3 probar-kaneo.py --tras-reinicio  # docker compose down + up y vuelve a leer lo creado
```

Desplegado el 2026-12-16: 34/34 y 6/6 contra producción.
