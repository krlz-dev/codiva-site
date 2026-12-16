#!/usr/bin/env python3
"""Kaneo: ZooMinder Clinic project with its epic and initial setup tasks (in English).

Idempotent. Tasks are matched by their key (the part before " · ", e.g. "FE-01.1"),
so re-running updates titles and descriptions in place instead of duplicating them,
and task numbers (ZM-1…) and relations are preserved.

Kaneo has no native "epic": the epic is a parent task labelled `epic`, and the rest
hang from it as subtasks (`subtask` relation), which gives the progress counter.

Auth: API key of Carlos's account (x-api-key), never his password.
"""
import json, sys, urllib.request, urllib.error

BASE = "https://board.codiva.cl"
CLAVE = json.load(open("/root/.secrets/kaneo-prueba-estado.json"))["api_key"]

def api(metodo, ruta, cuerpo=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    r = urllib.request.Request(BASE + "/api" + ruta, data=datos, method=metodo,
                               headers={"Content-Type": "application/json", "Origin": BASE, "x-api-key": CLAVE})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            cuerpo = resp.read()
            return json.loads(cuerpo) if cuerpo else None
    except urllib.error.HTTPError as e:
        sys.exit(f"ERROR {metodo} {ruta}: {e.code} {(e.read() or b'')[:300].decode(errors='replace')}")

# ── 1. Cleanup of the deployment validation workspace ──────────────────────
for w in api("GET", "/workspace"):
    if w["slug"] == "pruebas-despliegue":
        api("POST", "/auth/organization/delete", {"organizationId": w["id"]})
        print("deleted workspace «Pruebas de despliegue»")
# The «validacion-despliegue» API key is removed by hand in Settings → API Keys:
# Kaneo requires a session (not an API key) to manage keys.

WID = next(w for w in api("GET", "/workspace") if w["slug"] == "codiva")["id"]

# ── 2. Workspace labels (renaming the old Spanish one if present) ─────────
ETIQUETAS = {"epic": "purple", "frontend": "blue", "backend": "green", "setup": "gray"}
RENOMBRAR = {"épica": "epic"}
# Kaneo keeps one workspace-level label definition (taskId = null) plus a copy per
# task it is attached to. A rename must cover ALL rows with the old name, or the
# picker keeps offering the old one.
todas = api("GET", f"/label/workspace/{WID}")
for viejo, nuevo in RENOMBRAR.items():
    for l in todas:
        if l["name"] == viejo:
            api("PUT", f"/label/{l['id']}", {"name": nuevo, "color": ETIQUETAS[nuevo]})
            print(f"label renamed: {viejo} → {nuevo} ({'definition' if l['taskId'] is None else 'on a task'})")
# Workspace-level definitions only (taskId = null): those are what the picker offers.
labels = {l["name"]: l["id"] for l in api("GET", f"/label/workspace/{WID}") if l["taskId"] is None}
for nombre, color in ETIQUETAS.items():
    if nombre not in labels:
        labels[nombre] = api("POST", "/label", {"name": nombre, "color": color, "workspaceId": WID})["id"]

# ── 3. Project ─────────────────────────────────────────────────────────────
p = next((x for x in api("GET", f"/project?workspaceId={WID}") if x["slug"] == "ZM"), None)
if not p:
    p = api("POST", "/project", {"name": "ZooMinder Clinic", "workspaceId": WID, "icon": "Stethoscope", "slug": "ZM"})
PID = p["id"]
api("PUT", f"/project/{PID}", {
    "name": "ZooMinder Clinic", "icon": "Stethoscope", "slug": "ZM", "isPublic": False, "includeSubtasks": True,
    "description": "Free platform for small veterinary clinics: patients, owners, consultations and medical records. "
                   "MVP = epic EP01. Out of scope for now: payments, inventory, online store, marketplace.",
})

existentes = {}
tablero = api("GET", f"/task/tasks/{PID}")["data"]
for col in tablero.get("columns", []):
    for t in col.get("tasks", []):
        existentes[t["title"].split(" · ")[0]] = t
# Backlog (status «planned») lives outside the board columns.
for t in tablero.get("plannedTasks", []) or []:
    existentes[t["title"].split(" · ")[0]] = t

def tarea(titulo, descripcion, etiquetas, prioridad="high"):
    clave = titulo.split(" · ")[0]
    t = existentes.get(clave)
    if t:
        if t["title"] != titulo:
            api("PUT", f"/task/title/{t['id']}", {"title": titulo})
        api("PUT", f"/task/description/{t['id']}", {"description": descripcion})
        ya = {l["name"] for l in t.get("labels", [])}
        for e in etiquetas:
            if e not in ya:
                api("PUT", f"/label/{labels[e]}/task", {"taskId": t["id"]})
        return t["id"], False
    t = api("POST", f"/task/{PID}", {"title": titulo, "description": descripcion, "priority": prioridad, "status": "planned"})
    for e in etiquetas:
        api("PUT", f"/label/{labels[e]}/task", {"taskId": t["id"]})
    existentes[clave] = t
    return t["id"], True

relaciones = {(r["sourceTaskId"], r["targetTaskId"], r["relationType"])
              for r in (lambda x: x.get("data", x) if isinstance(x, dict) else x)(api("GET", f"/task-relation/project/{PID}"))}
def relacion(origen, destino, tipo):
    if (origen, destino, tipo) not in relaciones:
        api("POST", "/task-relation", {"sourceTaskId": origen, "targetTaskId": destino, "relationType": tipo})
        relaciones.add((origen, destino, tipo))

# ── 4. Epic ───────────────────────────────────────────────────────────────
EPICA, _ = tarea("ZM-EP01 · Basic patient and consultation management", """\
**User story:** as a veterinarian, I want to register my patients and their owners, manage their consultations and access their medical history, so that medical information stays organized and treatment follow-up is easier.

## Scope
Clinics and staff · owners · patients · clinical consultations · medical history · treatments · basic scheduling.

**Out of scope (later epics):** vaccines and prescriptions (EP02), ZooMinder Pet integration (EP03), payments (EP04), inventory (EP05), online store (EP06), distributors (EP07), marketplace (EP08).

## Initial domain model
`Clinic` veterinary clinic · `User` staff or administrator · `Owner` pet owner · `Patient` animal patient · `Appointment` booking · `Consultation` clinical visit and history · `Treatment` prescribed treatment.

## Team agreements
REST + OpenAPI · UUID identifiers · JSON · token-based authentication · standardized error format · ISO 8601 dates · development / staging / production environments · **multi-tenant per clinic**. The frontend works against mocks generated from the OpenAPI spec while the backend is being built.

## Plan (initial estimate, 3 two-week sprints)
1. **Foundations** — project setup, authentication, clinics, owners, patients; design system and navigation.
2. **Clinical management** — consultations, medical history, treatments; patient record view.
3. **Stabilization** — scheduling, security, auditing, testing, deployment and E2E.

## MVP Definition of Done
- [ ] A clinic can sign up and log in.
- [ ] A staff member can register an owner.
- [ ] An owner can have multiple pets.
- [ ] A staff member can record a consultation.
- [ ] Consultations appear in the patient's history.
- [ ] Treatments can be recorded.
- [ ] Follow-up appointments can be scheduled.
- [ ] A clinic cannot access another clinic's data.
- [ ] The system is deployed and available for a pilot clinic.
""", ["epic"], "urgent")

# ── 5. Initial setup: shared contract, frontend and backend ───────────────
CONTRATO, _ = tarea("ZM-00 · Initial OpenAPI contract (auth, clinics, owners, patients)", """\
First agreement between teams: lets frontend and backend work in parallel.

- [ ] Versioned OpenAPI 3.1 spec in the backend repository.
- [ ] Sprint 1 resources: authentication, `Clinic`, `Owner`, `Patient`.
- [ ] Standard error format (RFC 9457 *problem+json*) and pagination.
- [ ] Conventions: UUIDs, ISO 8601, English naming in the API.
- [ ] Reviewed and approved by both teams.
""", ["backend", "frontend", "setup"], "urgent")

FE = [
    ("FE-01.1 · Create the Next.js project", """\
- [ ] Next.js (latest stable) with App Router and TypeScript in `strict` mode.
- [ ] Single package manager (pnpm) and pinned Node version (`.nvmrc` / `engines`).
- [ ] Base structure: `src/app`, `src/components`, `src/lib`, `src/features`.
- [ ] README explaining how to run it locally.
"""),
    ("FE-01.2 · Frontend code quality tooling", """\
- [ ] ESLint + Prettier, format on save.
- [ ] Vitest + Testing Library with a sample test.
- [ ] Import aliases (`@/…`).
- [ ] `lint`, `test` and `build` scripts in `package.json`.
"""),
    ("FE-01.3 · Environment config and API client", """\
- [ ] Per-environment variables (development / staging / production) and `.env.example`.
- [ ] Typed API client generated from the OpenAPI spec (e.g. `openapi-typescript`).
- [ ] API mocks (MSW) to work without the backend.

*Blocked by ZM-00 (needs the contract).*
"""),
    ("FE-01.4 · Frontend CI and preview deployments", """\
- [ ] Pipeline on every PR: lint, test and build.
- [ ] Preview deployment per PR or a staging environment.
- [ ] Protected main branch: no merging with red CI.
"""),
]
BE = [
    ("BE-01.1 · Choose the stack and create the backend repository", """\
- [ ] Stack decision recorded (short ADR: language, framework, ORM).
- [ ] Repository organized by layers or domain modules.
- [ ] README explaining how to run it locally.
"""),
    ("BE-01.2 · Database and migrations", """\
- [ ] PostgreSQL with versioned migrations from day one.
- [ ] UUID keys and `created_at` / `updated_at` timestamps in UTC.
- [ ] `clinics` table and `clinic_id` column as the basis for multi-tenant isolation.
- [ ] Seed data for development.
"""),
    ("BE-01.3 · API skeleton", """\
- [ ] `/health` endpoint.
- [ ] OpenAPI spec served by the API (browsable docs).
- [ ] Error handling using the format agreed in ZM-00.
- [ ] Structured logging and configuration via environment variables.
"""),
    ("BE-01.4 · Local environment and backend CI", """\
- [ ] Docker Compose to run API + database locally.
- [ ] Pipeline on every PR: lint, tests and build.
- [ ] A sample integration test against a real database (no mocks).
"""),
]

ids, nuevas, actualizadas = {}, 0, 0
for titulo, desc in FE:
    ids[titulo.split(" · ")[0]], creada = tarea(titulo, desc, ["frontend", "setup"])
    nuevas += creada; actualizadas += not creada
for titulo, desc in BE:
    ids[titulo.split(" · ")[0]], creada = tarea(titulo, desc, ["backend", "setup"])
    nuevas += creada; actualizadas += not creada

for tid in [CONTRATO, *ids.values()]:
    relacion(EPICA, tid, "subtask")
relacion(CONTRATO, ids["FE-01.3"], "blocks")
relacion(CONTRATO, ids["BE-01.3"], "blocks")

print(f"project: ZooMinder Clinic (ZM) · setup tasks created {nuevas}, updated {actualizadas}")
print(f"{BASE}/dashboard/workspace/{WID}/project/{PID}/board")
print("(listing: python3 ver-zoominder.py)")
