"""Acceso al SV241: dispositivo real por puerto serie y simulador.

Las dos clases tienen la misma interfaz, asi el resto de la aplicacion
no sabe (ni le importa) si esta hablando con la caja o con el simulador.
"""
from __future__ import annotations

import math
import random
import threading
import time

from . import protocolo as P
from .i18n import _

try:  # pyserial solo hace falta para el dispositivo real
    import serial
    import serial.tools.list_ports
    HAY_PYSERIAL = True
except ImportError:  # pragma: no cover
    serial = None
    HAY_PYSERIAL = False

PUERTO_SIMULADOR = "SIMULADOR"


def listar_puertos() -> list[dict]:
    """Puertos serie disponibles. El CH340 se marca porque es el chip del SV241."""
    puertos = []
    if HAY_PYSERIAL:
        for p in serial.tools.list_ports.comports():
            desc = p.description or ""
            puertos.append({
                "puerto": p.device,
                "descripcion": desc,
                "ch340": "CH340" in desc.upper() or (p.vid == 0x1A86),
            })
    return puertos


def buscar_ch340() -> str | None:
    for p in listar_puertos():
        if p["ch340"]:
            return p["puerto"]
    return None


class ErrorDispositivo(Exception):
    pass


class DispositivoSerie:
    """SV241 real conectado por USB serie (CH340)."""

    simulado = False

    def __init__(self, puerto: str, baudios: int = 115200, espera_arranque: float = 2.0):
        if not HAY_PYSERIAL:
            raise ErrorDispositivo(_("Falta pyserial: instala con  pip install pyserial"))
        self.puerto = puerto
        self.baudios = baudios
        self.espera_arranque = espera_arranque
        self._ser = None
        self._lock = threading.Lock()

    @property
    def descripcion(self) -> str:
        return _("{p} · {b} baudios", p=self.puerto, b=self.baudios)

    def conectar(self) -> None:
        ser = serial.Serial()
        ser.port = self.puerto
        ser.baudrate = self.baudios
        ser.timeout = 0.5
        ser.write_timeout = 1
        ser.dtr = False   # evita, en lo posible, reiniciar la placa al abrir
        ser.rts = False
        try:
            ser.open()
        except serial.SerialException as e:
            raise ErrorDispositivo(_("No se pudo abrir {p}: {e}. ¿Esta abierto N.I.N.A., el driver ASCOM o la app de SVBONY?",
                                     p=self.puerto, e=e)) from e
        time.sleep(self.espera_arranque)
        ser.reset_input_buffer()
        self._ser = ser
        try:  # comprobacion: debe contestar al comando de estado
            self.leer_estado()
        except Exception as e:
            self.desconectar()
            raise ErrorDispositivo(_("{p} se abrio pero no contesta como un SV241 ({e})", p=self.puerto, e=e)) from e

    def desconectar(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:
                pass
        self._ser = None

    @property
    def conectado(self) -> bool:
        return self._ser is not None and self._ser.is_open

    def _pedir(self, cmd: int, p1: int, p2: int, n_resp: int) -> bytes:
        if not self.conectado:
            raise ErrorDispositivo(_("No conectado"))
        with self._lock:
            try:
                self._ser.reset_input_buffer()
                self._ser.write(P.trama(cmd, p1, p2))
                self._ser.flush()
                limite = time.time() + 1.5
                while time.time() < limite:   # sincroniza con la cabecera 0x24
                    b = self._ser.read(1)
                    if not b:
                        break
                    if b[0] == P.CABECERA:
                        return b + self._ser.read(n_resp - 1)
            except serial.SerialException as e:
                self.desconectar()
                raise ErrorDispositivo(_("Error de comunicacion: {e}", e=e)) from e
        raise ErrorDispositivo(_("Sin respuesta al comando 0x{c}", c=f"{cmd:02x}"))

    def leer_estado(self) -> P.Estado:
        return P.interpretar_estado(self._pedir(P.CMD_ESTADO, 0, 0, P.LONG_ESTADO))

    def leer_sensor(self, cmd: int) -> float:
        return P.interpretar_sensor(cmd, self._pedir(cmd, 0, 0, P.LONG_SENSOR))

    def fijar_canal(self, canal: int, valor: int) -> None:
        # La respuesta a CMD 01 aun no se conoce: se lee lo que llegue y se ignora.
        if not self.conectado:
            raise ErrorDispositivo(_("No conectado"))
        with self._lock:
            self._ser.reset_input_buffer()
            self._ser.write(P.trama(P.CMD_CANAL, canal, valor))
            self._ser.flush()
            time.sleep(0.1)
            self._ser.read(self._ser.in_waiting or 0)


class Simulador:
    """SV241 de mentira para probar la aplicacion sin la caja."""

    simulado = True

    def __init__(self, *_, **__):
        self.puerto = PUERTO_SIMULADOR
        self._conectado = False
        self._lock = threading.Lock()
        self._estado = P.Estado(salidas=[False] * P.N_INTERRUPTORES,
                                regulable=0, pwm1=0, pwm2=0)
        self._t0 = time.time()
        self._temp_lente = 9.0

    @property
    def descripcion(self) -> str:
        return _("Simulador (sin SV241 conectado)")

    def conectar(self) -> None:
        time.sleep(0.3)
        self._conectado = True

    def desconectar(self) -> None:
        self._conectado = False

    @property
    def conectado(self) -> bool:
        return self._conectado

    def _ambiente(self) -> tuple[float, float]:
        m = (time.time() - self._t0) / 60
        temp = 10.0 - m * 0.05 + math.sin(m / 3) * 0.4
        hum = min(97.0, 78 + m * 0.3 + math.sin(m / 5) * 2)
        return temp, hum

    def leer_estado(self) -> P.Estado:
        if not self._conectado:
            raise ErrorDispositivo(_("No conectado"))
        with self._lock:
            e = self._estado
            return P.Estado(list(e.salidas), e.regulable, e.pwm1, e.pwm2)

    def leer_sensor(self, cmd: int) -> float:
        if not self._conectado:
            raise ErrorDispositivo(_("No conectado"))
        temp, hum = self._ambiente()
        e = self._estado
        if cmd == P.CMD_TEMP_LENTE:
            objetivo = temp - 1.5 + (e.pwm1 / 255) * 7
            self._temp_lente += (objetivo - self._temp_lente) * 0.15
            return round(self._temp_lente + random.uniform(-0.05, 0.05), 2)
        if cmd == P.CMD_TEMP_AMBIENTE:
            return round(temp + random.uniform(-0.05, 0.05), 2)
        if cmd == P.CMD_HUMEDAD:
            return round(hum + random.uniform(-0.3, 0.3), 2)
        cargas = [12, 28, 3, 3, 3, 4.5, 2]
        w = 2 + sum(c for c, on in zip(cargas, e.salidas) if on)
        w += e.pwm1 / 255 * 12 + e.pwm2 / 255 * 12 + e.regulable / 253 * 4
        if cmd == P.CMD_TENSION:
            return round(12.45 - w * 0.004 + random.uniform(-0.01, 0.01), 2)
        if cmd == P.CMD_POTENCIA:
            return round(w + random.uniform(-0.2, 0.2), 2)
        raise ErrorDispositivo(_("Comando desconocido 0x{c}", c=f"{cmd:02x}"))

    def fijar_canal(self, canal: int, valor: int) -> None:
        if not self._conectado:
            raise ErrorDispositivo(_("No conectado"))
        with self._lock:
            if 0 <= canal < P.N_INTERRUPTORES:
                self._estado.salidas[canal] = bool(valor)
            elif canal == P.CANAL_REGULABLE:
                self._estado.regulable = min(valor, P.REGULABLE_MAX_BRUTO)
            elif canal == P.CANAL_PWM1:
                self._estado.pwm1 = valor
            elif canal == P.CANAL_PWM2:
                self._estado.pwm2 = valor


def crear(puerto: str, baudios: int):
    if puerto.upper() == PUERTO_SIMULADOR:
        return Simulador()
    return DispositivoSerie(puerto, baudios)
