#!/usr/bin/env python3
"""Lee de vuelta el proyecto ZooMinder Clinic en Kaneo (solo lectura, con API key)."""
import json, urllib.request
K = json.load(open("/root/.secrets/kaneo-prueba-estado.json"))["api_key"]
def g(r):
    return json.load(urllib.request.urlopen(urllib.request.Request("https://board.codiva.cl/api" + r, headers={"x-api-key": K}), timeout=30))
ws = [w for w in g("/workspace") if w["slug"] == "codiva"][0]
p = [x for x in g("/project?workspaceId=" + ws["id"]) if x["slug"] == "ZM"][0]
b = g("/task/tasks/" + p["id"])
d = b["data"]
print("data:", type(d).__name__, list(d)[:8] if isinstance(d, dict) else len(d), "| paginación:", b["pagination"])
cols = d.get("columns", []) if isinstance(d, dict) else []
filas = []
for c in cols:
    for t in c.get("tasks", []):
        filas.append((t.get("number"), c.get("name"), t.get("priority"), [l["name"] for l in t.get("labels", [])], t.get("title"), t.get("subtaskCount") or t.get("subtasks")))
for n, col, pr, lab, tit, sub in sorted(filas, key=lambda x: x[0] or 0):
    print(f"  ZM-{n:<3} {col:<10} {pr:<7} {','.join(lab):<24} {tit}{'  ['+str(sub)+']' if sub else ''}")
print("total:", len(filas))
