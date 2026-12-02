"""Executa de ServicIA para Anna.

Protocolo: JSON-RPC 2.0, un mensaje por linea en stdin/stdout.
Metodos: describe, health, invoke. La herramienta `diagnosticar` llama a
POST /api/orchestrate de ServicIA y devuelve el JSON tal cual.
Solo stdlib, sin dependencias.
"""

import json
import os
import sys
import urllib.error
import urllib.request

VERSION = "0.1.1"
BASE_URL = os.environ.get(
    "SERVICIA_URL", "https://hackathon-open-ai-vibing-studio-cod.vercel.app"
).rstrip("/")
# Anna corta a los ~65 s; dejamos margen para responder con error claro.
TIMEOUT_S = float(os.environ.get("SERVICIA_TIMEOUT_S", "55"))

MANIFEST = {
    # "name" tiene que ser identico al tool_id minteado: el Agent descarta el plugin si falta.
    "name": "tool-vibingstudiocode-servicia-97mxk2uz",
    "display_name": "ServicIA",
    "version": VERSION,
    "description": (
        "Diagnostica un problema de hogar o servicio (plomeria, electricidad, "
        "gas, aire acondicionado, etc.), estima costo y horas, y recomienda "
        "profesionales explicando por que."
    ),
    "tools": [
        {
            "name": "diagnosticar",
            "description": (
                "Usar cuando el usuario cuenta un problema que necesita un "
                "profesional. Devuelve diagnostico (rubro, especialidad, urgencia, "
                "certificaciones, rango de costo en guaranies, horas) y los "
                "profesionales recomendados con su explicacion."
            ),
            "parameters": [
                {"name": "texto", "type": "string", "required": True,
                 "description": "El problema contado por el usuario, con sus palabras."},
                {"name": "lat", "type": "number", "required": False,
                 "description": "Latitud del usuario, para priorizar profesionales cercanos."},
                {"name": "lon", "type": "number", "required": False,
                 "description": "Longitud del usuario."},
                {"name": "modo", "type": "string", "required": False,
                 "description": "'economico' (por defecto) o 'completo' (agrega busqueda web)."},
            ],
        }
    ],
    "runtime": {"type": "uv", "min_version": "0.1.0"},
}


def err(message):
    # Anna espera InvokeResult: {"success": false, "error": "<texto>"}
    return {"success": False, "error": message}


def diagnosticar(args):
    texto = args.get("texto")
    if not isinstance(texto, str) or not texto.strip():
        return err("Falta 'texto' con el problema.")
    modo = args.get("modo") or "economico"
    if modo not in ("economico", "completo"):
        return err("'modo' debe ser 'economico' o 'completo'.")
    body = {"texto": texto.strip()[:4000], "modoIA": modo}
    lat, lon = args.get("lat"), args.get("lon")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        body["ubicacion"] = {"lat": lat, "lon": lon}

    req = urllib.request.Request(
        BASE_URL + "/api/orchestrate",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            return {"success": True, "data": json.loads(resp.read().decode("utf-8"))}
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("error") or str(e)
        except Exception:
            msg = str(e)
        if e.code == 429:
            msg += " (limite de la demo, reintentar en %s s)" % e.headers.get("Retry-After", "?")
        return err("HTTP %d: %s" % (e.code, msg))
    except Exception as e:  # timeout, red caida, JSON roto
        return err(str(e))


TOOLS = {"diagnosticar": diagnosticar}


def handle(req):
    method = req.get("method")
    params = req.get("params") or {}
    if method == "describe":
        return MANIFEST
    if method == "health":
        return {"status": "ok", "version": VERSION}
    if method == "invoke":
        fn = TOOLS.get(params.get("tool"))
        if fn is None:
            return err("Herramienta desconocida: %r" % params.get("tool"))
        return fn(params.get("arguments") or {})
    raise LookupError(method)


def main():
    # Windows usa cp1252 por defecto: leer UTF-8 y escribir JSON en ASCII puro.
    sys.stdin.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            if "id" not in req:  # notificacion: no se responde
                continue
            try:
                out = {"jsonrpc": "2.0", "id": req["id"], "result": handle(req)}
            except LookupError:
                out = {"jsonrpc": "2.0", "id": req["id"],
                       "error": {"code": -32601, "message": "Method not found: %r" % req.get("method")}}
        sys.stdout.write(json.dumps(out) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
