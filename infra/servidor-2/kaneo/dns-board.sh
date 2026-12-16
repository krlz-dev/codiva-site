#!/usr/bin/env bash
# DNS de board.codiva.cl → 5.222.97.208. Respaldo primero, validar, aplicar (overwrite:false).
set -euo pipefail
set -a; . /root/.secrets/hostinger.env; set +a
API=https://developers.hostinger.com/api/dns/v1
DOM=codiva.cl
H=(-H "Authorization: Bearer $HOSTINGER_TOKEN" -H "Content-Type: application/json")

RESPALDO=/root/.secrets/dns-$DOM-$(date -u +%Y%m%dT%H%M%SZ).json
curl -fsS "${H[@]}" "$API/zones/$DOM" > "$RESPALDO"
chmod 600 "$RESPALDO"
echo "respaldo: $RESPALDO ($(python3 -c "import json;print(len(json.load(open('$RESPALDO'))))" ) registros)"

# board no debe existir aún como CNAME (un CNAME junto a un A es inválido).
python3 - "$RESPALDO" <<'PY'
import json, sys
z = json.load(open(sys.argv[1]))
ya = [r for r in z if r["name"] == "board"]
print("board antes:", [(r["type"], [x["content"] for x in r["records"]]) for r in ya] or "no existe")
if any(r["type"] == "CNAME" for r in ya):
    sys.exit("ERROR: board es CNAME; borrarlo antes de crear el A")
PY

CUERPO='{"overwrite": false, "zone": [{"name": "board", "type": "A", "ttl": 300, "records": [{"content": "5.222.97.208"}]}]}'
echo -n "validar: "; curl -sS -o /dev/null -w "%{http_code}\n" -X POST "${H[@]}" -d "$CUERPO" "$API/zones/$DOM/validate"
[ "${1:-}" = aplicar ] || { echo "(solo validado; pasar 'aplicar' para cambiar)"; exit 0; }
echo -n "aplicar: "; curl -sS -o /dev/null -w "%{http_code}\n" -X PUT "${H[@]}" -d "$CUERPO" "$API/zones/$DOM"

# Comprobar que el resto de la zona sigue igual (MX, SPF, DKIM, los otros A).
DESPUES=$(mktemp); curl -fsS "${H[@]}" "$API/zones/$DOM" > "$DESPUES"
python3 - "$RESPALDO" "$DESPUES" <<'PY'
import json, sys
clave = lambda z: {(r["name"], r["type"], tuple(sorted(x["content"] for x in r["records"]))) for r in z}
a, d = clave(json.load(open(sys.argv[1]))), clave(json.load(open(sys.argv[2])))
print("añadido:", sorted(d - a))
print("perdido:", sorted(a - d) or "nada")
PY
rm -f "$DESPUES"
