"""Prueba de humo de la Executa. Uso:

    python test_smoke.py          # describe, health, errores (sin red)
    python test_smoke.py --live   # ademas llama a la API real de ServicIA
"""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
proc = subprocess.Popen(
    [sys.executable, str(HERE / "servicia_executa.py")],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
)
_id = 0


def call(method, params=None):
    global _id
    _id += 1
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": _id, "method": method,
                                 "params": params or {}}, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    resp = json.loads(proc.stdout.readline())
    assert resp["jsonrpc"] == "2.0" and resp["id"] == _id, resp
    assert ("result" in resp) ^ ("error" in resp), resp
    return resp


info = call("describe")["result"]
assert info["name"] == "tool-vibingstudiocode-servicia-97mxk2uz" and info["display_name"] and info["version"] and info["tools"], info
assert info["tools"][0]["name"] == "diagnosticar"

assert call("health")["result"]["status"] == "ok"
assert call("nope")["error"]["code"] == -32601

r = call("invoke", {"tool": "diagnosticar", "arguments": {}})["result"]
assert r["success"] is False and "texto" in r["error"], r
r = call("invoke", {"tool": "otra", "arguments": {}})["result"]
assert r["success"] is False and "desconocida" in r["error"], r

if "--live" in sys.argv:
    r = call("invoke", {"tool": "diagnosticar", "arguments": {
        "texto": "Se me rompió una cañería en el baño y pierde agua por la pared",
        "lat": -25.29, "lon": -57.58}})["result"]
    assert r["success"] is True, r
    d = r["data"]["diagnostico"]
    print("live OK:", d["categoria"], "/", d["sub_especialidad"],
          "| matches:", len(r["data"]["matches"]))

proc.stdin.close()
proc.wait(timeout=5)
print("smoke OK")
