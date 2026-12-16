#!/usr/bin/env python3
"""Kaneo: limpia lo de pruebas y crea el proyecto ZooMinder con su épica y tareas de setup.

Idempotente: si el proyecto ya existe no duplica tareas (busca por título).
Kaneo no tiene «épicas»: la épica es una tarea madre con etiqueta `épica` y las
demás cuelgan de ella como subtareas (relación `subtask`), con su progreso.
"""
import json, sys, urllib.request, urllib.error, http.cookiejar

BASE = "https://board.codiva.cl"
# Autenticación por API key (x-api-key) de la cuenta de Carlos: no usa su contraseña.
CLAVE = json.load(open("/root/.secrets/kaneo-prueba-estado.json"))["api_key"]
frasco = http.cookiejar.CookieJar()
abrir = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(frasco))

def api(metodo, ruta, cuerpo=None, esperado=(200, 201, 204)):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    r = urllib.request.Request(BASE + "/api" + ruta, data=datos, method=metodo,
                               headers={"Content-Type": "application/json", "Origin": BASE, "x-api-key": CLAVE})
    try:
        with abrir.open(r, timeout=60) as resp:
            cuerpo = resp.read()
            return json.loads(cuerpo) if cuerpo else None
    except urllib.error.HTTPError as e:
        texto = (e.read() or b"")[:300].decode(errors="replace")
        if e.code in esperado:
            return None
        sys.exit(f"ERROR {metodo} {ruta}: {e.code} {texto}")


# ── 1. Limpieza de lo creado durante la validación del despliegue ──────────
for w in api("GET", "/workspace"):
    if w["slug"] == "pruebas-despliegue":
        api("POST", "/auth/organization/delete", {"organizationId": w["id"]})
        print("borrado espacio «Pruebas de despliegue»")
# La API key «validacion-despliegue» que usa este script se borra a mano desde
# Settings → API Keys: Kaneo exige sesión (no API key) para gestionar claves.

ws = next(w for w in api("GET", "/workspace") if w["slug"] == "codiva")
WID = ws["id"]
# (Sin set-active: es de sesión y con API key falla. Cada llamada lleva el workspaceId.)

# ── 2. Etiquetas del espacio ───────────────────────────────────────────────
ETIQUETAS = {"épica": "purple", "frontend": "blue", "backend": "green", "setup": "gray"}
existentes = {l["name"]: l["id"] for l in api("GET", f"/label/workspace/{WID}")}
for nombre, color in ETIQUETAS.items():
    if nombre not in existentes:
        existentes[nombre] = api("POST", "/label", {"name": nombre, "color": color, "workspaceId": WID})["id"]
print("etiquetas:", ", ".join(ETIQUETAS))

# ── 3. Proyecto ────────────────────────────────────────────────────────────
proyectos = api("GET", f"/project?workspaceId={WID}")
p = next((x for x in proyectos if x["slug"] == "ZM"), None)
if not p:
    p = api("POST", "/project", {"name": "ZooMinder Clinic", "workspaceId": WID, "icon": "Stethoscope", "slug": "ZM"})
PID = p["id"]
api("PUT", f"/project/{PID}", {
    "name": "ZooMinder Clinic", "icon": "Stethoscope", "slug": "ZM", "isPublic": False, "includeSubtasks": True,
    "description": "Plataforma gratuita para pequeñas veterinarias: pacientes, tutores, consultas e historial clínico. "
                   "MVP = épica EP01. Fuera de alcance por ahora: pagos, inventario, tienda, marketplace.",
})
print("proyecto: ZooMinder Clinic (ZM)")

tareas = {}
# El tablero viene en data.columns[].tasks; se usa para no duplicar por título.
tablero = api("GET", f"/task/tasks/{PID}")["data"]
for col in tablero.get("columns", []):
    for t in col.get("tasks", []):
        tareas[t["title"]] = t

def tarea(titulo, descripcion, etiquetas, prioridad="high"):
    if titulo in tareas:
        return tareas[titulo]["id"]
    t = api("POST", f"/task/{PID}", {"title": titulo, "description": descripcion,
                                     "priority": prioridad, "status": "to-do"})
    for e in etiquetas:
        api("PUT", f"/label/{existentes[e]}/task", {"taskId": t["id"]})
    tareas[titulo] = t
    return t["id"]

def relacion(origen, destino, tipo):
    try:
        api("POST", "/task-relation", {"sourceTaskId": origen, "targetTaskId": destino, "relationType": tipo})
    except SystemExit as e:
        if "409" not in str(e): raise

# ── 4. Épica ──────────────────────────────────────────────────────────────
EPICA = tarea("ZM-EP01 · Gestión básica de pacientes y consultas veterinarias", """\
**Historia:** como médico veterinario, quiero registrar a mis pacientes y sus tutores, gestionar sus consultas y acceder a su historial clínico, para mantener organizada la información médica y facilitar el seguimiento de los tratamientos.

## Alcance
Veterinarias y profesionales · tutores · pacientes · consultas clínicas · historial clínico · tratamientos · agenda básica.

**Fuera de alcance (épicas posteriores):** vacunas y recetas (EP02), integración con ZooMinder Pet (EP03), pagos (EP04), inventario (EP05), tienda (EP06), distribuidores (EP07), marketplace (EP08).

## Modelo de dominio inicial
`Clinic` veterinaria · `User` profesional o administrador · `Owner` tutor · `Patient` paciente · `Appointment` reserva · `Consultation` atención e historial · `Treatment` tratamiento indicado.

## Acuerdos entre equipos
REST + OpenAPI · IDs UUID · JSON · autenticación por tokens · errores en formato estándar · fechas ISO 8601 · entornos development / staging / production · **multi-tenant por veterinaria**. El frontend trabaja con mocks generados del OpenAPI mientras se construye el backend.

## Plan (estimación inicial, 3 sprints de 2 semanas)
1. **Fundamentos** — proyecto, autenticación, clínicas, tutores, pacientes; diseño y navegación.
2. **Gestión clínica** — consultas, historial, tratamientos; ficha del paciente.
3. **Estabilización** — agenda, seguridad, auditoría, pruebas, despliegue y E2E.

## Definition of Done del MVP
- [ ] Una veterinaria puede registrarse e iniciar sesión.
- [ ] Un profesional puede registrar un tutor.
- [ ] Un tutor puede tener múltiples mascotas.
- [ ] Un profesional puede registrar una consulta.
- [ ] Las consultas aparecen en el historial del paciente.
- [ ] Se pueden registrar tratamientos.
- [ ] Se pueden agendar próximas consultas.
- [ ] Una veterinaria no puede acceder a datos de otra.
- [ ] El sistema está desplegado y disponible para una clínica piloto.
""", ["épica"], "urgent")

# ── 5. Setup inicial: contrato compartido, frontend y backend ─────────────
CONTRATO = tarea("ZM-00 · Contrato OpenAPI inicial (auth, clínicas, tutores, pacientes)", """\
Primer acuerdo entre equipos: permite que frontend y backend avancen en paralelo.

- [ ] Esquema OpenAPI 3.1 versionado en el repositorio del backend.
- [ ] Recursos del Sprint 1: autenticación, `Clinic`, `Owner`, `Patient`.
- [ ] Formato de error estándar (RFC 9457 *problem+json*) y paginación.
- [ ] Convenciones: UUID, ISO 8601, nombres en inglés en la API.
- [ ] Revisado y aprobado por ambos equipos.
""", ["backend", "frontend", "setup"], "urgent")

FE = [
    ("FE-01.1 · Crear proyecto Next.js", """\
- [ ] Next.js (última estable) con App Router y TypeScript en modo `strict`.
- [ ] Gestor de paquetes único (pnpm) y versión de Node fijada (`.nvmrc` / `engines`).
- [ ] Estructura base: `src/app`, `src/components`, `src/lib`, `src/features`.
- [ ] README con cómo levantarlo en local.
"""),
    ("FE-01.2 · Calidad de código del frontend", """\
- [ ] ESLint + Prettier con formato al guardar.
- [ ] Vitest + Testing Library con una prueba de ejemplo.
- [ ] Alias de imports (`@/…`).
- [ ] Scripts `lint`, `test`, `build` en `package.json`.
"""),
    ("FE-01.3 · Configuración de entornos y cliente de API", """\
- [ ] Variables de entorno por entorno (development / staging / production) y `.env.example`.
- [ ] Cliente de API tipado generado desde el OpenAPI (p. ej. `openapi-typescript`).
- [ ] Mocks del API (MSW) para trabajar sin backend.

*Bloqueada por ZM-00 (necesita el contrato).*
"""),
    ("FE-01.4 · CI del frontend y despliegue de previsualización", """\
- [ ] Pipeline en cada PR: lint, test y build.
- [ ] Despliegue de previsualización por PR o entorno de staging.
- [ ] Rama principal protegida: no se fusiona con el CI en rojo.
"""),
]
BE = [
    ("BE-01.1 · Definir stack y crear el repositorio del backend", """\
- [ ] Decisión de stack registrada (ADR breve: lenguaje, framework, ORM).
- [ ] Repositorio con estructura por capas o módulos de dominio.
- [ ] README con cómo levantarlo en local.
"""),
    ("BE-01.2 · Base de datos y migraciones", """\
- [ ] PostgreSQL con migraciones versionadas desde el primer día.
- [ ] Claves UUID y marcas `created_at` / `updated_at` en UTC.
- [ ] Tabla `clinics` y columna `clinic_id` como base del aislamiento multi-tenant.
- [ ] Datos semilla para desarrollo.
"""),
    ("BE-01.3 · Esqueleto de la API", """\
- [ ] Endpoint `/health`.
- [ ] OpenAPI servido por la API (documentación navegable).
- [ ] Manejo de errores con el formato acordado en ZM-00.
- [ ] Logs estructurados y configuración por variables de entorno.
"""),
    ("BE-01.4 · Entorno local y CI del backend", """\
- [ ] Docker Compose para levantar API + base de datos en local.
- [ ] Pipeline en cada PR: lint, tests y build.
- [ ] Una prueba de integración de ejemplo contra la base real (no mocks).
"""),
]

ids = {}
for titulo, desc in FE:
    ids[titulo] = tarea(titulo, desc, ["frontend", "setup"])
for titulo, desc in BE:
    ids[titulo] = tarea(titulo, desc, ["backend", "setup"])

for tid in [CONTRATO, *ids.values()]:
    relacion(EPICA, tid, "subtask")
relacion(CONTRATO, ids["FE-01.3 · Configuración de entornos y cliente de API"], "blocks")
relacion(CONTRATO, ids["BE-01.3 · Esqueleto de la API"], "blocks")
print("creadas:", 1, "épica +", 1 + len(FE) + len(BE), "tareas de setup")

# ── 6. Lectura de vuelta ──────────────────────────────────────────────────
rel = api("GET", f"/task-relation/{EPICA}")
hijos = [r for r in rel if r["relationType"] == "subtask" and r["sourceTaskId"] == EPICA] if isinstance(rel, list) else rel
print("subtareas de la épica:", len(hijos) if isinstance(hijos, list) else hijos)
print("espacios:", [w["name"] for w in api("GET", "/workspace")])
print(f"{BASE}/dashboard/workspace/{WID}/project/{PID}/board")
print("(listado: python3 ver-zoominder.py)")
