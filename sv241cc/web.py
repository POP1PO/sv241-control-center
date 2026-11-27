"""Panel web y API JSON interna de SV241 Control Center."""
from __future__ import annotations

import json
import logging
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import AUTOR, NOMBRE_APP, VERSION
from . import dispositivo as D
from . import nina
from .config import NOMBRES_CANALES, carpeta_datos
from .i18n import _
from . import instalacion as inst
from .servicio import Servicio, SinPermiso

log = logging.getLogger("sv241.web")


def carpeta_estaticos() -> Path:
    return Path(__file__).resolve().parent / "static"


class ErrorPeticion(Exception):
    pass


class ServidorWeb:
    def __init__(self, servicio: Servicio, alpaca=None, al_salir=None, mqtt=None, actualizaciones=None):
        self.servicio = servicio
        self.alpaca = alpaca
        self.mqtt = mqtt
        self.actualizaciones = actualizaciones
        self.al_salir = al_salir or (lambda: None)
        self.httpd: ThreadingHTTPServer | None = None
        self.inicio = time.time()

    def iniciar(self) -> None:
        cfg = self.servicio.cfg["web"]
        host = "127.0.0.1" if cfg["solo_este_pc"] else "0.0.0.0"
        self.httpd = ThreadingHTTPServer((host, cfg["puerto"]), self._manejador())
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, name="web", daemon=True).start()
        self.servicio.evento(_("Panel web en {url}", url=f"http://{'127.0.0.1' if host.startswith('127') else 'localhost'}:{cfg['puerto']}"))

    def parar(self) -> None:
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()

    # ------------------------------------------------------------------ API
    def api(self, verbo: str, ruta: str, cuerpo: dict, query: dict):
        s = self.servicio
        cfg = s.cfg
        if verbo == "GET":
            if ruta == "/api/estado":
                d = s.instantanea()
                d["canales"] = [{"canal": NOMBRES_CANALES[i], **c} for i, c in enumerate(cfg["canales"])]
                d["calentador_cfg"] = cfg["calentador"]
                d["alpaca_clientes"] = bool(self.alpaca and self.alpaca.switch.conectado)
                return d
            if ruta == "/api/config":
                return {"config": cfg.copia(), "info": self.info()}
            if ruta == "/api/puertos":
                return {"puertos": D.listar_puertos(), "pyserial": D.HAY_PYSERIAL,
                        "ch340": D.buscar_ch340()}
            if ruta == "/api/historial":
                minutos = float(query.get("min", "60"))
                desde = time.time() - minutos * 60
                return {"puntos": [p for p in list(s.historial) if p["t"] >= desde]}
            if ruta == "/api/nina":
                return nina.comprobar(cfg["nina"])
            if ruta == "/api/eventos":
                return {"eventos": list(s.eventos)[-80:]}
            if ruta == "/api/programa":
                return self.programa()
            if ruta == "/api/salud":
                return {"ok": True}
            if ruta == "/api/observatorio":
                return {
                    **s.sensores.datos(),
                    "noche": s.noche(),
                    "acciones": s.proximas_acciones(),
                    "automatizacion": cfg["automatizacion"]["activo"],
                    "mqtt": {"activo": cfg["mqtt"]["activo"], "conectado": bool(self.mqtt and self.mqtt.conectado),
                             "error": self.mqtt.error if self.mqtt else ""},
                    "actualizaciones": dict(self.actualizaciones.estado) if self.actualizaciones else None,
                }
            if ruta == "/api/movimiento":
                return s.sensores.grafica_movimiento()
        else:
            if ruta == "/api/config":
                antes = cfg.copia()
                nuevo = cfg.actualizar(cuerpo)
                cambio_conexion = (antes["puerto"], antes["baudios"]) != (nuevo["puerto"], nuevo["baudios"])
                def servidores(c):
                    return (c["web"]["puerto"], c["web"]["solo_este_pc"], c["alpaca"]["activo"],
                            c["alpaca"]["puerto"], c["alpaca"]["solo_este_pc"], c["alpaca"]["discovery"])
                reiniciar = servidores(antes) != servidores(nuevo)
                if (antes["gps"], antes["modulo"]["puerto"], antes["modulo"]["baudios"]) != \
                        (nuevo["gps"], nuevo["modulo"]["puerto"], nuevo["modulo"]["baudios"]):
                    s.sensores.aplicar()
                if antes["mqtt"] != nuevo["mqtt"] and self.mqtt:
                    self.mqtt.reiniciar()
                if cambio_conexion:
                    s.evento(_("Puerto cambiado a {p}: reconectando", p=nuevo['puerto']))
                    s.reconectar()
                return {"config": nuevo, "reiniciar_app": reiniciar}
            if ruta == "/api/gps/hora":
                r = s.sensores.ajustar_hora()
                s.evento(r["mensaje"], "info" if r["ok"] else "aviso")
                return r
            if ruta == "/api/modulo/cero":
                v = s.sensores.poner_cero()
                if v is None:
                    raise ErrorPeticion(_("El módulo de sensores no está enviando datos"))
                return {"ok": True, "cero": v}
            if ruta == "/api/actualizaciones":
                if not self.actualizaciones:
                    raise ErrorPeticion(_("No disponible"))
                return self.actualizaciones.comprobar()
            if ruta == "/api/probar":
                return s.probar_puerto(self._req(cuerpo, "puerto"))
            if ruta == "/api/reconectar":
                s.reconectar()
                return {"ok": True}
            if ruta == "/api/salida":
                s.fijar_salida(int(self._req(cuerpo, "canal")), bool(self._req(cuerpo, "encendida")))
                return {"ok": True}
            if ruta == "/api/regulable":
                s.fijar_regulable(float(self._req(cuerpo, "voltios")))
                return {"ok": True}
            if ruta == "/api/pwm":
                s.fijar_pwm(int(self._req(cuerpo, "canal")), float(self._req(cuerpo, "pct")))
                return {"ok": True}
            if ruta == "/api/calentador":
                s.fijar_calentador_auto(bool(self._req(cuerpo, "auto")))
                return {"ok": True}
            if ruta == "/api/secuencia":
                accion = self._req(cuerpo, "accion")
                if accion == "cancelar":
                    s.cancelar_secuencia()
                else:
                    s.iniciar_secuencia(accion)
                return {"ok": True}
            if ruta == "/api/nina/abrir":
                return {"ok": True, "mensaje": s.abrir_nina()}
            if ruta == "/api/inicio":
                activo = bool(self._req(cuerpo, "activo"))
                if activo != inst.inicio_activado():
                    inst.poner_inicio(activo)
                    s.evento(_("Arranque con Windows activado") if activo else _("Arranque con Windows desactivado"))
                return self.programa()
            if ruta == "/api/salir":
                s.evento(_("Programa cerrado desde el panel"))
                threading.Timer(0.5, self.al_salir).start()
                return {"ok": True}
            if ruta == "/api/desinstalar":
                s.evento(_("SV241 Control Center desinstalado"))
                inst.desinstalar()
                threading.Timer(0.5, self.al_salir).start()
                return {"ok": True}
            if ruta == "/api/todas":
                enc = bool(self._req(cuerpo, "encendida"))
                for i in range(7):
                    s.fijar_salida(i, enc)
                return {"ok": True}
        raise LookupError(ruta)

    @staticmethod
    def _req(cuerpo: dict, clave: str):
        if clave not in cuerpo:
            raise ErrorPeticion(_("Falta '{c}'", c=clave))
        return cuerpo[clave]

    def programa(self) -> dict:
        return {"es_windows": inst.es_windows(), "inicio_windows": inst.inicio_activado(),
                "instalado": inst.instalado_aqui()}

    def info(self) -> dict:
        return {"app": NOMBRE_APP, "version": VERSION, "autor": AUTOR,
                "carpeta_datos": str(carpeta_datos()), "pyserial": D.HAY_PYSERIAL,
                "python": sys.version.split()[0], "inicio": self.inicio}

    # ------------------------------------------------------------------ HTTP
    def _manejador(self):
        srv = self
        estaticos = carpeta_estaticos()
        tipos = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".ico": "image/x-icon"}

        class Manejador(BaseHTTPRequestHandler):
            server_version = "SV241ControlCenter"

            def log_message(self, fmt, *args):
                log.debug("%s - %s", self.address_string(), fmt % args)

            def _enviar(self, datos: bytes, tipo: str, estado=200):
                self.send_response(estado)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(datos)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(datos)

            def _json(self, obj, estado=200):
                self._enviar(json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                             "application/json; charset=utf-8", estado)

            def do_GET(self):
                url = urllib.parse.urlsplit(self.path)
                if url.path.startswith("/api/"):
                    return self._api("GET", url, {})
                nombre = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
                ruta = (estaticos / nombre).resolve()
                if estaticos.resolve() not in ruta.parents or not ruta.is_file():
                    return self._enviar(b"No encontrado", "text/plain", 404)
                self._enviar(ruta.read_bytes(), tipos.get(ruta.suffix, "application/octet-stream"))

            def do_POST(self):
                url = urllib.parse.urlsplit(self.path)
                n = int(self.headers.get("Content-Length") or 0)
                try:
                    cuerpo = json.loads(self.rfile.read(n) or b"{}") if n else {}
                except ValueError:
                    return self._json({"error": _("JSON no válido")}, 400)
                self._api("POST", url, cuerpo if isinstance(cuerpo, dict) else {})

            def _api(self, verbo, url, cuerpo):
                query = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
                try:
                    self._json(srv.api(verbo, url.path, cuerpo, query))
                except LookupError:
                    self._json({"error": _("Ruta desconocida {r}", r=url.path)}, 404)
                except SinPermiso as e:
                    self._json({"error": str(e)}, 403)
                except (ErrorPeticion, ValueError, TypeError, OSError) as e:
                    self._json({"error": str(e)}, 400)
                except D.ErrorDispositivo as e:
                    self._json({"error": str(e)}, 503)
                except Exception as e:
                    log.exception("Error en la API")
                    self._json({"error": _("Error interno: {e}", e=e)}, 500)

        return Manejador
