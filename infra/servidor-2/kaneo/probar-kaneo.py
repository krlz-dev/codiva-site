#!/usr/bin/env python3
"""Validación de Kaneo en producción (board.codiva.cl).

    python3 probar-kaneo.py

Comprueba lo que pide el encargo y su CONTROL NEGATIVO:
  · HTTPS: certificado válido, http → https, cabeceras.
  · Autenticación: login correcto; sin sesión → 401; clave mala → rechazo;
    registro público cerrado.
  · Proyectos e incidencias: crear proyecto, crear tarea, cambiar estado,
    comentar, leer de vuelta.
  · API key (x-api-key) y MCP (/api/mcp + descubrimiento OAuth).
  · Persistencia: ver `--tras-reinicio`, que reinicia los contenedores y
    vuelve a leer lo creado.

Usa la cuenta de administrador (en /root/.secrets/kaneo-admin.env) y un
espacio de trabajo de prueba «Pruebas de despliegue» que deja creado
para la comprobación de persistencia.
"""
import json, ssl, socket, subprocess, sys, time, urllib.request, urllib.error, http.cookiejar

BASE = "https://board.codiva.cl"
ENV = dict(l.strip().split("=", 1) for l in open("/root/.secrets/kaneo-admin.env") if "=" in l)
ESTADO = "/root/.secrets/kaneo-prueba-estado.json"
fallos = []

def ok(c, t, d=""):
    print(f"  {'✓' if c else '✗'} {t}{(' — ' + str(d)[:220]) if d and not c else ''}")
    if not c: fallos.append(t)

class Cliente:
    def __init__(s, cabeceras=None):
        s.frasco = http.cookiejar.CookieJar()
        s.abrir = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(s.frasco))
        s.extra = cabeceras or {}
    def __call__(s, metodo, ruta, cuerpo=None, extra=None):
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        h = {"Content-Type": "application/json", "Origin": BASE, "Accept": "application/json, text/event-stream"}
        h.update(s.extra); h.update(extra or {})
        r = urllib.request.Request(BASE + ruta, data=datos, method=metodo, headers=h)
        try:
            with s.abrir.open(r, timeout=30) as resp:
                cuerpo = resp.read()
                try: return resp.status, json.loads(cuerpo or b"null"), dict(resp.headers)
                except ValueError: return resp.status, cuerpo.decode(errors="replace"), dict(resp.headers)
        except urllib.error.HTTPError as e:
            return e.code, (e.read() or b"")[:400].decode(errors="replace"), dict(e.headers)

def entrar():
    c = Cliente()
    s, r, _ = c("POST", "/api/auth/sign-in/email", {"email": ENV["KANEO_ADMIN_EMAIL"], "password": ENV["KANEO_ADMIN_PASSWORD"]})
    return c, s, r

def tras_reinicio():
    est = json.load(open(ESTADO))
    print("=== persistencia: reiniciar los contenedores y volver a leer ===")
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "srv5222",
                        "cd /root/infra/kaneo && docker compose down && docker compose up -d --wait && docker compose ps --format '{{.Name}} {{.Status}}'"],
                       capture_output=True, text=True, timeout=300)
    print("   ", r.stdout.strip().replace("\n", " | "))
    ok("healthy" in r.stdout and r.returncode == 0, "los dos contenedores vuelven sanos tras `down` + `up`", r.stderr[-300:])
    c, s, _ = entrar()
    ok(s == 200, "la cuenta sigue existiendo y entra")
    s, t, _ = c("GET", f"/api/task/{est['tarea']}")
    ok(s == 200 and isinstance(t, dict) and t.get("title") == est["titulo"], "la tarea sigue ahí con su título", (s, t))
    ok(isinstance(t, dict) and t.get("status") == est["estado"], f"y con su estado «{est['estado']}»", t.get("status") if isinstance(t, dict) else t)
    s, cm, _ = c("GET", f"/api/comment/{est['tarea']}")
    textos = [x.get("content", "") for x in cm] if isinstance(cm, list) else []
    ok(any(est["comentario"] in x for x in textos), "el comentario sigue ahí", textos)
    s, _, _ = Cliente({"x-api-key": est["api_key"]})("GET", "/api/workspace")
    ok(s == 200, "la API key sigue valiendo tras el reinicio (secretos estables)", s)
    print(f"\n{'TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'}")
    sys.exit(1 if fallos else 0)

if "--tras-reinicio" in sys.argv:
    tras_reinicio()

print("=== HTTPS ===")
ctx = ssl.create_default_context()
with socket.create_connection(("board.codiva.cl", 443), timeout=15) as sk:
    with ctx.wrap_socket(sk, server_hostname="board.codiva.cl") as tls:
        cert = tls.getpeercert()
dias = (ssl.cert_time_to_seconds(cert["notAfter"]) - time.time()) / 86400
ok(dias > 30, f"certificado válido para board.codiva.cl, verificado por el sistema ({dias:.0f} días restantes)")
r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code} %{redirect_url}", "http://board.codiva.cl/"], capture_output=True, text=True)
ok(r.stdout.startswith("308 https://"), "http redirige a https", r.stdout)
anon = Cliente()
s, cuerpo, h = anon("GET", "/")
ok(s == 200 and "<html" in str(cuerpo).lower(), "la web carga por HTTPS")

print("\n=== autenticación ===")
s, r, _ = anon("GET", "/api/workspace")
ok(s == 401, "sin sesión, la API responde 401", s)
s, r, _ = Cliente()("POST", "/api/auth/sign-in/email", {"email": ENV["KANEO_ADMIN_EMAIL"], "password": "clave-incorrecta-123"})
ok(s in (401, 403), "con clave incorrecta, rechaza", s)
s, r, _ = Cliente()("POST", "/api/auth/sign-up/email", {"email": "intruso@ejemplo.cl", "password": "Clave-segura-12345", "name": "Intruso"})
ok(s >= 400, "🔴 el registro público está cerrado (nadie se puede dar de alta solo)", (s, r))
s, r, _ = Cliente()("POST", "/api/auth/sign-in/anonymous", {})
ok(s >= 400, "el acceso de invitado está cerrado", s)
c, s, r = entrar()
ok(s == 200, "el administrador entra con su clave", (s, r))
s, yo, _ = c("GET", "/api/auth/get-session")
ok(isinstance(yo, dict) and yo.get("user", {}).get("email") == ENV["KANEO_ADMIN_EMAIL"], "la sesión es la del administrador")

print("\n=== espacio de trabajo, proyecto e incidencias ===")
s, ws, _ = c("GET", "/api/workspace")
ws = ws if isinstance(ws, list) else []
w = next((x for x in ws if x.get("slug") == "pruebas-despliegue"), None)
if not w:
    s, w, _ = c("POST", "/api/auth/organization/create", {"name": "Pruebas de despliegue", "slug": "pruebas-despliegue"})
    ok(s == 200 and isinstance(w, dict) and w.get("id"), "crear espacio de trabajo", (s, w))
wid = w["id"]
c("POST", "/api/auth/organization/set-active", {"organizationId": wid})
sello = time.strftime("%H%M%S")
s, p, _ = c("POST", "/api/project", {"name": f"Validación {sello}", "workspaceId": wid, "icon": "Layout", "slug": f"V{sello[-4:]}"})
ok(s in (200, 201) and isinstance(p, dict) and p.get("id"), "crear proyecto", (s, p))
pid = p["id"]
s, cols, _ = c("GET", f"/api/column/{pid}")
slugs = [x.get("slug") or x.get("id") for x in cols] if isinstance(cols, list) else []
ok(len(slugs) >= 2, f"el proyecto trae columnas: {slugs}", cols)
titulo = f"Probar el despliegue {sello}"
s, t, _ = c("POST", f"/api/task/{pid}", {"title": titulo, "description": "Creada por la validación.", "priority": "high", "status": slugs[0]})
ok(s in (200, 201) and isinstance(t, dict) and t.get("id"), "crear incidencia", (s, t))
tid = t["id"]
ok(isinstance(t, dict) and str(t.get("number") or "") != "", f"la incidencia recibe número: {p.get('slug')}-{t.get('number')}")
destino = slugs[-1]
s, r, _ = c("PUT", f"/api/task/status/{tid}", {"status": destino})
ok(s == 200, f"mover la incidencia a «{destino}»", (s, r))
comentario = f"Comentario de validación {sello}"
s, r, _ = c("POST", f"/api/comment/{tid}", {"content": comentario})
ok(s in (200, 201), "comentar la incidencia", (s, r))
s, leida, _ = c("GET", f"/api/task/{tid}")
ok(isinstance(leida, dict) and leida.get("status") == destino and leida.get("title") == titulo, "al leerla de vuelta tiene el estado y título nuevos", leida)
s, lista, _ = c("GET", f"/api/task/tasks/{pid}")
ok(s == 200 and titulo in json.dumps(lista, ensure_ascii=False), "aparece en el tablero del proyecto")

print("\n=== API key ===")
s, k, _ = c("POST", "/api/auth/api-key/create", {"name": "validacion-despliegue"})
clave_api = k.get("key") if isinstance(k, dict) else None
ok(bool(clave_api), "crear API key", (s, k))
s, r, _ = Cliente({"x-api-key": clave_api or ""})("GET", "/api/workspace")
ok(s == 200 and any(x.get("id") == wid for x in r if isinstance(r, list)), "la API key lee los espacios de trabajo sin cookie", (s, r))
s, r, _ = Cliente({"x-api-key": "clave-falsa"})("GET", "/api/workspace")
ok(s == 401, "una API key falsa da 401", s)

print("\n=== MCP ===")
s, meta, _ = anon("GET", "/.well-known/oauth-protected-resource/api/mcp")
ok(s == 200 and isinstance(meta, dict) and meta.get("resource", "").startswith(BASE), "descubrimiento OAuth del recurso MCP con la URL pública", (s, meta))
s, meta, _ = anon("GET", "/.well-known/oauth-authorization-server/api")
ok(s == 200 and isinstance(meta, dict) and str(meta.get("issuer", "")).startswith(BASE), "metadatos del servidor de autorización con la URL pública", (s, meta))
init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "validacion", "version": "1"}}}
s, r, h = anon("POST", "/api/mcp", init)
ok(s == 401 and "www-authenticate" in {k.lower() for k in h}, "MCP sin token: 401 y apunta al OAuth", (s, r))
# El MCP acepta tokens de SESIÓN (los que entrega el OAuth al aprobar un
# cliente), no API keys: así lo valida mcp/index.ts con auth.api.getSession.
# Con el plugin `bearer` de better-auth, el login entrega ese token en la
# cabecera set-auth-token; es el mismo tipo que recibe un cliente OAuth.
_, _, hl = Cliente()("POST", "/api/auth/sign-in/email", {"email": ENV["KANEO_ADMIN_EMAIL"], "password": ENV["KANEO_ADMIN_PASSWORD"]})
token = {k.lower(): v for k, v in hl.items()}.get("set-auth-token")
ok(bool(token), "el login entrega un token de sesión (bearer)")
s, r, _ = Cliente({"Authorization": f"Bearer {clave_api}"})("POST", "/api/mcp", init)
ok(s == 401, "MCP con una API key: 401 (solo acepta sesión OAuth, por diseño)", s)
mcp = Cliente({"Authorization": f"Bearer {token}"})
s, r, _ = mcp("POST", "/api/mcp", init)
ok(s == 200, "MCP con token de sesión: initialize responde", (s, r))
s, r, _ = mcp("POST", "/api/mcp", {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
herr = []
texto = r if isinstance(r, str) else json.dumps(r)
for linea in texto.splitlines():
    linea = linea[5:].strip() if linea.startswith("data:") else linea
    try: herr = [x["name"] for x in json.loads(linea)["result"]["tools"]]; break
    except Exception: pass
ok("create_task" in herr and "list_projects" in herr, f"MCP lista sus herramientas ({len(herr)})", texto[:200])
s, r, _ = mcp("POST", "/api/mcp", {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                    "params": {"name": "get_task", "arguments": {"taskId": tid}}})
texto = r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
ok(s == 200 and titulo in texto, "una herramienta MCP real (get_task) devuelve la incidencia creada", texto[:200])

print("\n=== IP real del cliente (proxy de confianza) ===")
log = subprocess.run(["ssh", "-o", "BatchMode=yes", "srv5222", "docker logs --since 5m kaneo 2>&1 | grep -oE '\"(ip|clientIp|remoteAddr)\":\"[^\"]+\"' | sort | uniq -c | head"], capture_output=True, text=True).stdout
mi_ip = subprocess.run(["curl", "-s", "https://api.ipify.org"], capture_output=True, text=True).stdout.strip()
print("    ", log.strip().replace("\n", " ") or "(los logs no traen IP)", "| IP de este servidor:", mi_ip)

json.dump({"tarea": tid, "titulo": titulo, "estado": destino, "comentario": comentario, "api_key": clave_api, "proyecto": pid, "workspace": wid},
          open(ESTADO, "w"))
import os; os.chmod(ESTADO, 0o600)
print(f"\n{'TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'}")
sys.exit(1 if fallos else 0)
