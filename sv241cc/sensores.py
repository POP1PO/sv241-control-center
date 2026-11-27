"""Sensores externos: GPS (NMEA) y módulo de inclinación y movimiento (ESP32 + MPU6050).

Cada puerto serie se lee en su propio hilo. Una misma línea puede ser:
  - NMEA ($GPGGA, $GNRMC…): de un GPS USB (p. ej. VK-172) o reenviada por el módulo.
  - JSON {"ax":..,"ay":..,"az":..} en g: muestras del acelerómetro del módulo.

Detector de movimiento: separa la aceleración «lenta» (gravedad, seguimiento y GoTo
de la montura) de la «rápida» (golpes, viento, un cable que tira) con una media
móvil exponencial. Un pico corto por encima del umbral es un golpe; si dura más
de unos segundos se considera un movimiento de la montura y no se avisa.
"""
from __future__ import annotations

import collections
import json
import logging
import math
import os
import threading
import time
from datetime import datetime, timezone

from .i18n import _

log = logging.getLogger("sv241.sensores")

try:
    import serial  # type: ignore
except ImportError:  # pragma: no cover
    serial = None


# ---------------------------------------------------------------- NMEA
def nmea_ok(linea: str) -> bool:
    if not linea.startswith("$") or "*" not in linea:
        return False
    cuerpo, _sep, chk = linea[1:].partition("*")
    x = 0
    for c in cuerpo:
        x ^= ord(c)
    try:
        return x == int(chk[:2], 16)
    except ValueError:
        return False


def _coord(valor: str, hemis: str) -> float | None:
    if not valor:
        return None
    try:
        grados_len = 2 if hemis in "NS" else 3
        g = float(valor[:grados_len]) + float(valor[grados_len:]) / 60
    except ValueError:
        return None
    return -g if hemis in "SW" else g


class EstadoGPS:
    def __init__(self):
        self.lat = self.lon = self.alt = None
        self.satelites = 0
        self.fijo = False
        self.utc: datetime | None = None
        self.recibido = 0.0          # última frase válida (time.time())
        self.fuente = ""

    def frase(self, linea: str) -> bool:
        if not nmea_ok(linea):
            return False
        campos = linea[1:linea.index("*")].split(",")
        tipo = campos[0][2:]
        if tipo == "GGA" and len(campos) >= 10:
            calidad = int(campos[6] or 0)
            self.fijo = calidad > 0
            self.satelites = int(campos[7] or 0)
            if self.fijo:
                self.lat = _coord(campos[2], campos[3])
                self.lon = _coord(campos[4], campos[5])
                try:
                    self.alt = float(campos[9])
                except ValueError:
                    pass
        elif tipo == "RMC" and len(campos) >= 10:
            if campos[2] == "A" and campos[1] and campos[9]:
                try:
                    hh, mm, ss = int(campos[1][:2]), int(campos[1][2:4]), float(campos[1][4:])
                    d, mo, a = int(campos[9][:2]), int(campos[9][2:4]), 2000 + int(campos[9][4:6])
                    self.utc = datetime(a, mo, d, hh, mm, int(ss), tzinfo=timezone.utc)
                except ValueError:
                    pass
        else:
            return True
        self.recibido = time.time()
        return True

    def datos(self) -> dict:
        activo = time.time() - self.recibido < 10
        return {
            "activo": activo, "fijo": self.fijo and activo, "satelites": self.satelites if activo else 0,
            "lat": self.lat, "lon": self.lon, "alt": self.alt,
            "utc": self.utc.isoformat() if self.utc else None,
            "desfase_s": round(time.time() - self.utc.timestamp(), 1) if self.utc and activo else None,
        }


# ---------------------------------------------------------------- movimiento
class DetectorMovimiento:
    """Inclinómetro y detector de golpes a partir de muestras del acelerómetro (g)."""

    TAU_S = 4.0          # media lenta: gravedad, para el inclinómetro
    TAU_RAPIDA_S = 0.5   # media rápida: sigue el seguimiento y los GoTo; lo que queda son golpes
    MAX_GOLPE_S = 3.0    # un exceso más largo que esto es la montura moviéndose
    HISTERESIS = 0.6     # el episodio acaba al bajar del 60 % del umbral

    def __init__(self):
        self.base = None                  # vector lento (gravedad)
        self.rapida = None
        self.t_ant = None
        self.dinamica_mg = 0.0
        self.picos = collections.deque(maxlen=600)    # (t, máx mg en ese segundo)
        self._seg = None
        self._max_seg = 0.0
        self._exceso_desde = None
        self._exceso_max = 0.0
        self.eventos = collections.deque(maxlen=200)  # (t, mg)
        self.recibido = 0.0

    def muestra(self, ax: float, ay: float, az: float, umbral_mg: float, t: float | None = None):
        t = time.time() if t is None else t
        self.recibido = t
        if self.base is None:
            self.base = [ax, ay, az]
            self.rapida = [ax, ay, az]
            self.t_ant = t
            return None
        dt = max(0.0, min(1.0, t - self.t_ant))
        self.t_ant = t
        k = 1 - math.exp(-dt / self.TAU_S) if dt > 0 else 0.0
        self.base = [b + (v - b) * k for b, v in zip(self.base, (ax, ay, az))]
        d = math.sqrt(sum((v - b) ** 2 for v, b in zip((ax, ay, az), self.rapida))) * 1000
        k2 = 1 - math.exp(-dt / self.TAU_RAPIDA_S) if dt > 0 else 0.0
        self.rapida = [b + (v - b) * k2 for b, v in zip(self.rapida, (ax, ay, az))]
        self.dinamica_mg = d
        seg = int(t)
        if seg != self._seg:
            if self._seg is not None:
                self.picos.append((self._seg, round(self._max_seg, 1)))
            self._seg, self._max_seg = seg, 0.0
        self._max_seg = max(self._max_seg, d)
        # clasificación: golpe corto frente a movimiento largo
        evento = None
        if d > umbral_mg or (self._exceso_desde is not None and d > umbral_mg * self.HISTERESIS):
            if self._exceso_desde is None:
                self._exceso_desde, self._exceso_max = t, d
            self._exceso_max = max(self._exceso_max, d)
        elif self._exceso_desde is not None:
            dur = t - self._exceso_desde
            if dur <= self.MAX_GOLPE_S:
                evento = (self._exceso_desde, round(self._exceso_max, 1))
                self.eventos.append(evento)
            self._exceso_desde = None
        return evento

    def inclinacion(self, eje: str, cero: float) -> float | None:
        if self.base is None:
            return None
        ax, ay, az = self.base
        v = {"x": ax, "y": ay, "z": az}[eje[-1]]
        resto = math.sqrt(max(1e-9, ax * ax + ay * ay + az * az - v * v))
        ang = math.degrees(math.atan2(v, resto))
        if eje.startswith("-"):
            ang = -ang
        return round(ang - cero, 1)

    def ultimo_evento(self) -> float | None:
        return self.eventos[-1][0] if self.eventos else None


# ---------------------------------------------------------------- lector serie
class LectorSerie(threading.Thread):
    def __init__(self, puerto: str, baudios: int, al_recibir, nombre: str):
        super().__init__(name=f"sv241-{nombre}", daemon=True)
        self.puerto, self.baudios, self.al_recibir = puerto, baudios, al_recibir
        self._parar = threading.Event()
        self.error = ""
        self.abierto = False

    def parar(self):
        self._parar.set()

    def run(self):
        while not self._parar.is_set():
            if serial is None:
                self.error = "pyserial"
                return
            try:
                with serial.Serial(self.puerto, self.baudios, timeout=1) as s:
                    self.abierto, self.error = True, ""
                    buf = b""
                    while not self._parar.is_set():
                        buf += s.read(256)
                        while b"\n" in buf:
                            linea, buf = buf.split(b"\n", 1)
                            texto = linea.decode("ascii", "ignore").strip()
                            if texto:
                                try:
                                    self.al_recibir(texto)
                                except Exception as e:  # una línea rara no debe tumbar el hilo
                                    log.debug("línea %r: %s", texto, e)
                        if len(buf) > 4096:
                            buf = b""
            except Exception as e:
                self.abierto, self.error = False, str(e)
            self._parar.wait(5)


# ---------------------------------------------------------------- simulador
def _con_checksum(cuerpo: str) -> str:
    x = 0
    for c in cuerpo:
        x ^= ord(c)
    return f"${cuerpo}*{x:02X}"


class SimuladorSensores(threading.Thread):
    """Datos de mentira para probar el panel sin GPS ni módulo (puerto «SIMULADOR»)."""

    def __init__(self, al_recibir, gps: bool, modulo: bool):
        super().__init__(name="sv241-sim-sensores", daemon=True)
        self.al_recibir, self.gps, self.modulo = al_recibir, gps, modulo
        self._parar = threading.Event()
        self.abierto, self.error, self.baudios = True, "", 0

    def parar(self):
        self._parar.set()

    def run(self):
        import random
        n = 0
        while not self._parar.wait(0.04):
            n += 1
            if self.modulo:
                golpe = 0.15 if n % 1500 == 0 else 0.0
                ang = math.radians(35 + 0.002 * (n % 3000))
                self.al_recibir(json.dumps({"ax": round(math.sin(ang) + golpe + random.gauss(0, 0.002), 4),
                                            "ay": round(random.gauss(0, 0.002), 4),
                                            "az": round(math.cos(ang) + random.gauss(0, 0.002), 4)}))
            if self.gps and n % 25 == 0:
                u = datetime.now(timezone.utc)
                hora = u.strftime("%H%M%S.00")
                self.al_recibir(_con_checksum(f"GPGGA,{hora},3956.400,N,00006.000,W,1,08,0.9,52.0,M,49.0,M,,"))
                self.al_recibir(_con_checksum(f"GPRMC,{hora},A,3956.400,N,00006.000,W,0.0,0.0,{u.strftime('%d%m%y')},,,A"))


# ---------------------------------------------------------------- conjunto
class Sensores:
    def __init__(self, cfg, evento):
        self.cfg = cfg
        self.evento = evento
        self.gps = EstadoGPS()
        self.mov = DetectorMovimiento()
        self.lectores: dict[str, LectorSerie] = {}
        self._hora_ajustada = 0.0
        self._lock = threading.Lock()

    # --- puertos
    def aplicar(self) -> None:
        """(Re)abre los puertos según la configuración."""
        quiero = {}
        g, m = self.cfg["gps"], self.cfg["modulo"]
        if g["puerto"]:
            quiero[g["puerto"]] = g["baudios"]
        if m["puerto"]:
            quiero[m["puerto"]] = m["baudios"]
        for p in list(self.lectores):
            if p not in quiero or self.lectores[p].baudios != quiero[p]:
                self.lectores.pop(p).parar()
        for p, b in quiero.items():
            if p not in self.lectores:
                if p.upper() == "SIMULADOR":
                    lec = SimuladorSensores(self._linea, g["puerto"].upper() == "SIMULADOR",
                                            m["puerto"].upper() == "SIMULADOR")
                    lec.baudios = b
                else:
                    lec = LectorSerie(p, b, self._linea, p)
                self.lectores[p] = lec
                lec.start()

    def parar(self) -> None:
        for lec in self.lectores.values():
            lec.parar()
        self.lectores.clear()

    def puertos_usados(self) -> set[str]:
        return set(self.lectores)

    # --- datos
    def _linea(self, texto: str) -> None:
        if texto.startswith("$"):
            with self._lock:
                self.gps.frase(texto)
            self._quizas_ajustar_hora()
        elif texto.startswith("{"):
            d = json.loads(texto)
            if "ax" in d:
                m = self.cfg["modulo"]
                ev = self.mov.muestra(float(d["ax"]), float(d["ay"]), float(d["az"]), float(m["umbral_mg"]))
                if ev:
                    self.evento(_("Movimiento detectado: {mg} mg", mg=ev[1]), "aviso")

    def ubicacion(self) -> tuple[float, float, float] | None:
        u = self.cfg["ubicacion"]
        gd = self.gps.datos()
        if u["desde_gps"] and gd["fijo"] and gd["lat"] is not None:
            return gd["lat"], gd["lon"], gd["alt"] or 0.0
        if u["lat"] or u["lon"]:
            return u["lat"], u["lon"], u["alt"]
        return None

    def datos(self) -> dict:
        m = self.cfg["modulo"]
        mov_activo = time.time() - self.mov.recibido < 5
        ult = self.mov.ultimo_evento()
        return {
            "gps": self.gps.datos(),
            "modulo": {
                "activo": mov_activo,
                "inclinacion": self.mov.inclinacion(m["eje"], m["cero"]) if mov_activo else None,
                "movimiento_mg": round(self.mov.dinamica_mg, 1) if mov_activo else None,
                "ultimo_golpe": ult,
                "golpes_10min": sum(1 for t, _mg in self.mov.eventos if time.time() - t < 600),
                "umbral_mg": m["umbral_mg"],
            },
            "puertos": {p: {"abierto": l.abierto, "error": l.error} for p, l in self.lectores.items()},
        }

    def grafica_movimiento(self) -> dict:
        return {"picos": list(self.mov.picos), "eventos": list(self.mov.eventos),
                "umbral_mg": self.cfg["modulo"]["umbral_mg"]}

    def poner_cero(self) -> float | None:
        m = self.cfg["modulo"]
        actual = self.mov.inclinacion(m["eje"], 0.0)
        if actual is None:
            return None
        self.cfg.actualizar({"modulo": {"cero": actual}})
        return actual

    # --- hora de Windows
    def _quizas_ajustar_hora(self) -> None:
        if not self.cfg["gps"]["ajustar_hora"] or time.time() - self._hora_ajustada < 3600:
            return
        d = self.gps.datos()
        if d["fijo"] and d["desfase_s"] is not None and abs(d["desfase_s"]) > 2:
            self._hora_ajustada = time.time()
            r = self.ajustar_hora()
            self.evento(r["mensaje"], "info" if r["ok"] else "aviso")

    def ajustar_hora(self) -> dict:
        d = self.gps.datos()
        if not d["fijo"] or not self.gps.utc:
            return {"ok": False, "mensaje": _("El GPS todavía no tiene posición ni hora")}
        if os.name != "nt":
            return {"ok": False, "mensaje": _("Ajustar la hora solo funciona en Windows")}
        import ctypes
        from ctypes import wintypes

        class SYSTEMTIME(ctypes.Structure):
            _fields_ = [(n, wintypes.WORD) for n in
                        ("wYear", "wMonth", "wDayOfWeek", "wDay", "wHour", "wMinute", "wSecond", "wMilliseconds")]
        # la frase RMC tiene ya un rato: se corrige con lo que ha pasado desde que llegó
        utc = datetime.fromtimestamp(self.gps.utc.timestamp() + (time.time() - self.gps.recibido), timezone.utc)
        st = SYSTEMTIME(utc.year, utc.month, 0, utc.day, utc.hour, utc.minute, utc.second, 0)
        if ctypes.windll.kernel32.SetSystemTime(ctypes.byref(st)):
            return {"ok": True, "mensaje": _("Hora de Windows ajustada con el GPS")}
        return {"ok": False, "mensaje": _("Windows no deja cambiar la hora: abre el programa como administrador")}
