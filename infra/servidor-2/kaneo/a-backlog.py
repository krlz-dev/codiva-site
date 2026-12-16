#!/usr/bin/env python3
"""Moves every ZooMinder Clinic task that is still in «To Do» to the Backlog (status planned).
Only touches to-do: anything already in progress or done is left alone."""
import json, urllib.request
K = json.load(open("/root/.secrets/kaneo-prueba-estado.json"))["api_key"]
def api(metodo, ruta, cuerpo=None):
    r = urllib.request.Request("https://board.codiva.cl/api" + ruta, method=metodo,
                               data=json.dumps(cuerpo).encode() if cuerpo is not None else None,
                               headers={"x-api-key": K, "Content-Type": "application/json", "Origin": "https://board.codiva.cl"})
    with urllib.request.urlopen(r, timeout=30) as resp:
        b = resp.read(); return json.loads(b) if b else None
w = [x for x in api("GET", "/workspace") if x["slug"] == "codiva"][0]
p = [x for x in api("GET", "/project?workspaceId=" + w["id"]) if x["slug"] == "ZM"][0]
d = api("GET", "/task/tasks/" + p["id"])["data"]
movidas = 0
for c in d["columns"]:
    for t in c["tasks"]:
        if t["status"] == "to-do":
            api("PUT", f"/task/status/{t['id']}", {"status": "planned"}); movidas += 1
d = api("GET", "/task/tasks/" + p["id"])["data"]
print("moved:", movidas)
print("board columns:", {c["name"]: len(c["tasks"]) for c in d["columns"]})
print("backlog:", sorted(t["number"] for t in d.get("plannedTasks") or []), "keys:", [k for k in d if "planned" in k.lower() or "backlog" in k.lower()])
