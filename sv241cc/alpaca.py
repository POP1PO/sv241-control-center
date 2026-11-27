"""Servidor ASCOM Alpaca: un dispositivo Switch para N.I.N.A.

N.I.N.A. se conecta por HTTP (normalmente en este mismo PC), no abre el
puerto COM: el puerto lo tiene siempre el servicio.

Interruptores expuestos (Id fijo, no cambia aunque renombres):
  0-6   salidas DC1-DC5, USB-C+USB1/2, USB3/4/5   (encendido/apagado)
  7     salida regulable                           (0-15,3 V)
  8, 9  PWM1, PWM2                                 (0-100 %)
  10    calentador automatico por punto de rocio   (encendido/apagado)
  11-15 sensores de solo lectura: tension, temp. ambiente, humedad,
        punto de rocio, temp. lente
  16    secuencia de encendido  (escribir 1 la lanza; vale 1 mientras se ejecuta)
  17    secuencia de apagado    (igual)
"""
from __future__ import annotations

import json
import logging
import socket
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import AUTOR, NOMBRE_APP, VERSION
from . import protocolo as P
from .config import NOMBRES_CANALES
from .i18n import _
from .servicio import Servicio, SinPermiso

log = logging.getLogger("sv241.alpaca")

PUERTO_DISCOVERY = 32227
INTERFACE_VERSION = 3

# Codigos de error ASCOM Alpaca
E_NO_IMPLEMENTADO = 0x400
E_VALOR_INVALIDO = 0x401
E_NO_CONECTADO = 0x407
E_OPERACION_INVALIDA = 0x40B
E_ACCION_NO_IMPLEMENTADA = 0x40C
E_DRIVER = 0x500


class ErrorAlpaca(Exception):
    def __init__(self, numero: int, mensaje: str):
        super().__init__(mensaje)
        self.numero = numero
        self.mensaje = mensaje


# (clave en sensores, nombre, min, max, paso)
SENSORES_SOLO_LECTURA = [
    ("tension", "Tensión de entrada (V)", 0.0, 20.0, 0.01),
    ("temp_ambiente", "Temperatura ambiente (°C)", -40.0, 60.0, 0.01),
    ("humedad", "Humedad (%)", 0.0, 100.0, 0.01),
    ("punto_rocio", "Punto de rocío (°C)", -60.0, 60.0, 0.01),
    ("temp_lente", "Temperatura lente (°C)", -40.0, 80.0, 0.01),
]
ID_CALENTADOR = 10
ID_PRIMER_SENSOR = 11
ID_SEC_ENCENDIDO = ID_PRIMER_SENSOR + len(SENSORES_SOLO_LECTURA)   # 16
ID_SEC_APAGADO = ID_SEC_ENCENDIDO + 1                              # 17
SECUENCIAS = {ID_SEC_ENCENDIDO: "encendido", ID_SEC_APAGADO: "apagado"}
MAX_SWITCH = ID_SEC_APAGADO + 1


class SwitchSV241:
    """Logica del Switch, separada del HTTP para poder probarla sola."""

    def __init__(self, servicio: Servicio):
        self.s = servicio
        self.conectado = False

    def _comprobar_id(self, i: int) -> None:
        if not 0 <= i < MAX_SWITCH:
            raise ErrorAlpaca(E_VALOR_INVALIDO, _("Id {i} fuera de rango (0-{m})", i=i, m=MAX_SWITCH - 1))

    def _datos(self) -> dict:
        if not self.conectado:
            raise ErrorAlpaca(E_NO_CONECTADO, _("El cliente no está conectado (Connected = False)"))
        d = self.s.instantanea()
        if d["estado_conexion"] != "conectado" or not d["datos"]:
            raise ErrorAlpaca(E_NO_CONECTADO, _("SV241 no disponible: {m}", m=d['mensaje']))
        return d["datos"]

    # --- descripcion
    def nombre(self, i: int) -> str:
        self._comprobar_id(i)
        if i < 10:
            n = self.s.cfg['canales'][i]['nombre']
            return f"{_(NOMBRES_CANALES[i])} · {_(n) if n == 'Libre' else n}"
        if i == ID_CALENTADOR:
            return _("Calentador automático (rocío)")
        if i in SECUENCIAS:
            return _("Secuencia de {n}", n=_(SECUENCIAS[i]))
        return _(SENSORES_SOLO_LECTURA[i - ID_PRIMER_SENSOR][1])

    def descripcion(self, i: int) -> str:
        self._comprobar_id(i)
        if i < P.N_INTERRUPTORES:
            return _("Salida {c} del SV241 (encendido/apagado)", c=NOMBRES_CANALES[i])
        if i == P.CANAL_REGULABLE:
            return _("Salida regulable del SV241 en voltios (0-15,3 V)")
        if i in (P.CANAL_PWM1, P.CANAL_PWM2):
            return _("{c} del SV241 en % (0-100)", c=NOMBRES_CANALES[i])
        if i == ID_CALENTADOR:
            return _("Control automático del calentador según el punto de rocío")
        if i in SECUENCIAS:
            return _("Ejecuta la secuencia de {n} configurada en el panel (1 mientras se ejecuta)", n=_(SECUENCIAS[i]))
        return _("Sensor de solo lectura: {n}", n=_(SENSORES_SOLO_LECTURA[i - ID_PRIMER_SENSOR][1]))

    def limites(self, i: int) -> tuple[float, float, float]:
        self._comprobar_id(i)
        if i < P.N_INTERRUPTORES or i == ID_CALENTADOR or i in SECUENCIAS:
            return 0.0, 1.0, 1.0
        if i == P.CANAL_REGULABLE:
            return 0.0, P.REGULABLE_MAX_V, 0.1
        if i in (P.CANAL_PWM1, P.CANAL_PWM2):
            return 0.0, 100.0, 1.0
        _, _, mn, mx, paso = SENSORES_SOLO_LECTURA[i - ID_PRIMER_SENSOR]
        return mn, mx, paso

    def puede_escribir(self, i: int) -> bool:
        self._comprobar_id(i)
        return i <= ID_CALENTADOR or i in SECUENCIAS

    # --- lectura
    def valor(self, i: int) -> float:
        self._comprobar_id(i)
        if i == ID_CALENTADOR:
            if not self.conectado:
                raise ErrorAlpaca(E_NO_CONECTADO, _("El cliente no está conectado"))
            return 1.0 if self.s.cfg["calentador"]["auto"] else 0.0
        if i in SECUENCIAS:
            if not self.conectado:
                raise ErrorAlpaca(E_NO_CONECTADO, _("El cliente no está conectado"))
            sec = self.s.secuencia
            return 1.0 if sec and sec["nombre"] == SECUENCIAS[i] else 0.0
        d = self._datos()
        if i < P.N_INTERRUPTORES:
            return 1.0 if d["salidas"][i] else 0.0
        if i == P.CANAL_REGULABLE:
            return round(d["regulable_v"], 1)
        if i == P.CANAL_PWM1:
            return float(d["pwm1_pct"])
        if i == P.CANAL_PWM2:
            return float(d["pwm2_pct"])
        clave = SENSORES_SOLO_LECTURA[i - ID_PRIMER_SENSOR][0]
        v = d["sensores"].get(clave)
        if v is None:
            raise ErrorAlpaca(E_DRIVER, _("Sin lectura de {c}", c=clave))
        return float(v)

    def estado(self, i: int) -> bool:
        mn, _, _ = self.limites(i)
        return self.valor(i) > mn

    # --- escritura
    def _escribir(self, fn, *args):
        if not self.conectado:
            raise ErrorAlpaca(E_NO_CONECTADO, _("El cliente no está conectado"))
        try:
            fn(*args)
        except SinPermiso as e:
            raise ErrorAlpaca(E_OPERACION_INVALIDA, str(e)) from e
        except ValueError as e:
            raise ErrorAlpaca(E_VALOR_INVALIDO, str(e)) from e
        except Exception as e:
            raise ErrorAlpaca(E_DRIVER, str(e)) from e

    def fijar_valor(self, i: int, v: float) -> None:
        self._comprobar_id(i)
        if not self.puede_escribir(i):
            raise ErrorAlpaca(E_NO_IMPLEMENTADO, _("El interruptor {i} es de solo lectura", i=i))
        mn, mx, _ = self.limites(i)
        if not mn <= v <= mx:
            raise ErrorAlpaca(E_VALOR_INVALIDO, _("Valor {v} fuera de rango ({mn}-{mx})", v=v, mn=mn, mx=mx))
        if i < P.N_INTERRUPTORES:
            self._escribir(self.s.fijar_salida, i, v >= 0.5)
        elif i == P.CANAL_REGULABLE:
            self._escribir(self.s.fijar_regulable, v)
        elif i in (P.CANAL_PWM1, P.CANAL_PWM2):
            self._escribir(self.s.fijar_pwm, i, v)
        elif i == ID_CALENTADOR:
            self._escribir(self.s.fijar_calentador_auto, v >= 0.5)
        elif i in SECUENCIAS:
            sec = self.s.secuencia
            if v >= 0.5:
                if not (sec and sec["nombre"] == SECUENCIAS[i]):
                    self._escribir(self.s.iniciar_secuencia, SECUENCIAS[i])
            elif sec and sec["nombre"] == SECUENCIAS[i]:
                self._escribir(self.s.cancelar_secuencia)

    def fijar_estado(self, i: int, estado: bool) -> None:
        mn, mx, _ = self.limites(i)
        self.fijar_valor(i, mx if estado else mn)

    def fijar_nombre(self, i: int, nombre: str) -> None:
        self._comprobar_id(i)
        if i >= 10:  # calentador, sensores y secuencias tienen nombre fijo
            raise ErrorAlpaca(E_NO_IMPLEMENTADO, _("Este interruptor no se puede renombrar"))
        if " · " in nombre:   # si N.I.N.A. devuelve el nombre completo, quita el prefijo
            nombre = nombre.split(" · ", 1)[1]
        canales = self.s.cfg.copia()["canales"]
        canales[i]["nombre"] = nombre.strip()[:40] or "Libre"
        self.s.cfg.actualizar({"canales": canales})


def _bool(texto: str) -> bool:
    t = (texto or "").strip().lower()
    if t in ("true", "1"):
        return True
    if t in ("false", "0"):
        return False
    raise ErrorAlpaca(E_VALOR_INVALIDO, _("Valor booleano no válido: {t}", t=repr(texto)))


class ServidorAlpaca:
    def __init__(self, servicio: Servicio, puerto_web: int):
        self.servicio = servicio
        self.switch = SwitchSV241(servicio)
        self.puerto_web = puerto_web
        self._tid = 0
        self._tid_lock = threading.Lock()
        self.httpd: ThreadingHTTPServer | None = None
        self.udp: socket.socket | None = None

    def siguiente_tid(self) -> int:
        with self._tid_lock:
            self._tid += 1
            return self._tid

    # --------------------------------------------------------------- arranque
    def iniciar(self) -> None:
        cfg = self.servicio.cfg["alpaca"]
        host = "127.0.0.1" if cfg["solo_este_pc"] else "0.0.0.0"
        self.httpd = ThreadingHTTPServer((host, cfg["puerto"]), self._manejador())
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, name="alpaca-http", daemon=True).start()
        self.servicio.evento(_("Switch Alpaca escuchando en {h}:{p}", h=host, p=cfg['puerto']))
        if cfg["discovery"]:
            try:
                self._iniciar_discovery(cfg["puerto"])
            except OSError as e:
                self.servicio.evento(_("Alpaca discovery no disponible ({e})", e=e), "aviso")

    def parar(self) -> None:
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
        if self.udp:
            self.udp.close()

    def _iniciar_discovery(self, puerto_alpaca: int) -> None:
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        udp.bind(("", PUERTO_DISCOVERY))
        self.udp = udp
        respuesta = json.dumps({"AlpacaPort": puerto_alpaca}).encode()

        def bucle():
            while True:
                try:
                    datos, origen = udp.recvfrom(1024)
                except OSError:
                    return
                if datos.strip().lower().startswith(b"alpacadiscovery1"):
                    try:
                        udp.sendto(respuesta, origen)
                    except OSError:
                        pass

        threading.Thread(target=bucle, name="alpaca-discovery", daemon=True).start()
        self.servicio.evento(_("Alpaca discovery activo (UDP {p})", p=PUERTO_DISCOVERY))

    # --------------------------------------------------------------- HTTP
    def _manejador(self):
        srv = self

        class Manejador(BaseHTTPRequestHandler):
            server_version = "SV241ControlCenter-Alpaca"

            def log_message(self, fmt, *args):
                log.debug("%s - %s", self.address_string(), fmt % args)

            def _params(self) -> dict:
                url = urllib.parse.urlsplit(self.path)
                params = urllib.parse.parse_qs(url.query, keep_blank_values=True)
                if self.command == "PUT":
                    n = int(self.headers.get("Content-Length") or 0)
                    cuerpo = self.rfile.read(n).decode("utf-8", "replace") if n else ""
                    params.update(urllib.parse.parse_qs(cuerpo, keep_blank_values=True))
                return {k.lower(): v[0] for k, v in params.items()}

            def _json(self, obj, estado=200):
                datos = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(estado)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)

            def _texto(self, texto, estado=400):
                datos = texto.encode("utf-8")
                self.send_response(estado)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)

            def do_GET(self):
                self._atender()

            def do_PUT(self):
                self._atender()

            def _atender(self):
                ruta = urllib.parse.urlsplit(self.path).path.rstrip("/").lower()
                try:
                    p = self._params()
                except Exception:
                    return self._texto(_("Parámetros no válidos"))
                try:
                    ctid = int(p.get("clienttransactionid", "0") or 0)
                except ValueError:
                    ctid = 0
                base = {"ClientTransactionID": ctid, "ServerTransactionID": srv.siguiente_tid()}

                if ruta.startswith("/setup"):
                    self.send_response(302)
                    self.send_header("Location", f"http://{self.headers.get('Host', '127.0.0.1').split(':')[0]}"
                                     f":{srv.puerto_web}/#ajustes")
                    self.end_headers()
                    return
                if ruta == "/management/apiversions":
                    return self._json({**base, "Value": [1]})
                if ruta == "/management/v1/description":
                    return self._json({**base, "Value": {
                        "ServerName": NOMBRE_APP, "Manufacturer": AUTOR,
                        "ManufacturerVersion": VERSION, "Location": "Observatorio"}})
                if ruta == "/management/v1/configureddevices":
                    return self._json({**base, "Value": [{
                        "DeviceName": "SV241 Pro", "DeviceType": "Switch", "DeviceNumber": 0,
                        "UniqueID": srv.servicio.cfg["alpaca"]["uuid"]}]})

                prefijo = "/api/v1/switch/0/"
                if not ruta.startswith(prefijo):
                    return self._texto(_("Ruta desconocida: {r}", r=ruta))
                metodo = ruta[len(prefijo):]
                try:
                    valor = srv.ejecutar(self.command, metodo, p)
                except KeyError as e:
                    return self._texto(_("Falta el parámetro {e}", e=e))
                except LookupError:
                    return self._texto(_("Método desconocido: {v} {m}", v=self.command, m=metodo))
                except ErrorAlpaca as e:
                    return self._json({**base, "ErrorNumber": e.numero, "ErrorMessage": e.mensaje})
                except Exception as e:  # nunca dejar al cliente sin respuesta
                    log.exception("Error Alpaca")
                    return self._json({**base, "ErrorNumber": E_DRIVER, "ErrorMessage": str(e)})
                r = {**base, "ErrorNumber": 0, "ErrorMessage": ""}
                if valor is not _SIN_VALOR:
                    r["Value"] = valor
                self._json(r)

        return Manejador

    def ejecutar(self, verbo: str, metodo: str, p: dict):
        sw = self.switch

        def id_():
            try:
                return int(p["id"])
            except ValueError as e:
                raise ErrorAlpaca(E_VALOR_INVALIDO, _("Id no válido: {i}", i=repr(p['id']))) from e

        def num(clave):
            try:
                return float(p[clave].replace(",", "."))
            except ValueError as e:
                raise ErrorAlpaca(E_VALOR_INVALIDO, _("{c} no válido: {v}", c=clave, v=repr(p[clave]))) from e

        if verbo == "GET":
            tabla = {
                "connected": lambda: sw.conectado,
                "connecting": lambda: False,
                "description": lambda: _("Switch Alpaca para la caja de alimentación SVBONY SV241 Pro"),
                "driverinfo": lambda: f"{NOMBRE_APP} {VERSION} · {AUTOR}",
                "driverversion": lambda: VERSION,
                "interfaceversion": lambda: INTERFACE_VERSION,
                "name": lambda: "SV241 Pro",
                "supportedactions": lambda: [],
                "devicestate": lambda: [],
                "maxswitch": lambda: MAX_SWITCH,
                "canwrite": lambda: sw.puede_escribir(id_()),
                "canasync": lambda: (sw._comprobar_id(id_()), False)[1],
                "getswitch": lambda: sw.estado(id_()),
                "getswitchvalue": lambda: sw.valor(id_()),
                "getswitchname": lambda: sw.nombre(id_()),
                "getswitchdescription": lambda: sw.descripcion(id_()),
                "minswitchvalue": lambda: sw.limites(id_())[0],
                "maxswitchvalue": lambda: sw.limites(id_())[1],
                "switchstep": lambda: sw.limites(id_())[2],
                "statechangecomplete": lambda: _no_impl("StateChangeComplete (CanAsync = False)"),
            }
        else:
            tabla = {
                "connected": lambda: _conectar(sw, _bool(p["connected"])),
                "connect": lambda: _conectar(sw, True),
                "disconnect": lambda: _conectar(sw, False),
                "setswitch": lambda: (sw.fijar_estado(id_(), _bool(p["state"])), _SIN_VALOR)[1],
                "setswitchvalue": lambda: (sw.fijar_valor(id_(), num("value")), _SIN_VALOR)[1],
                "setswitchname": lambda: (sw.fijar_nombre(id_(), p["name"]), _SIN_VALOR)[1],
                "setasync": lambda: _no_impl("SetAsync"),
                "setasyncvalue": lambda: _no_impl("SetAsyncValue"),
                "cancelasync": lambda: _no_impl("CancelAsync"),
                "action": lambda: _err(E_ACCION_NO_IMPLEMENTADA, _("No hay acciones propias")),
                "commandblind": lambda: _no_impl("CommandBlind"),
                "commandbool": lambda: _no_impl("CommandBool"),
                "commandstring": lambda: _no_impl("CommandString"),
            }
        if metodo not in tabla:
            raise LookupError(metodo)
        return tabla[metodo]()


_SIN_VALOR = object()


def _conectar(sw: SwitchSV241, estado: bool):
    antes = sw.conectado
    sw.conectado = estado
    sw.s.evento(_("Cliente Alpaca {estado}", estado=_("conectado" if estado else "desconectado")))
    if estado and not antes and sw.s.cfg["secuencias"]["encendido"]["al_conectar_alpaca"] \
            and sw.s.secuencia is None:
        try:
            sw.s.iniciar_secuencia("encendido")
        except Exception as e:  # no impedir que N.I.N.A. conecte
            sw.s.evento(_("Secuencia al conectar N.I.N.A.: {e}", e=e), "aviso")
    return _SIN_VALOR


def _no_impl(que: str):
    raise ErrorAlpaca(E_NO_IMPLEMENTADO, _("{q} no está implementado", q=que))


def _err(n: int, m: str):
    raise ErrorAlpaca(n, m)
