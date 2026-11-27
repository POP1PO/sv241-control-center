"""Cliente MQTT 3.1.1 mínimo (sin librerías) para domótica (Home Assistant, Node-RED…).

Publica el estado del SV241 cada pocos segundos y acepta órdenes:
  <prefijo>/estado                    JSON con todo
  <prefijo>/salida/<n>/set   ON|OFF   encender o apagar la salida n (0-6)
  <prefijo>/secuencia/set    encendido|apagado|cancelar
Con «Home Assistant» activado anuncia sensores e interruptores (MQTT discovery),
así aparecen solos en Home Assistant.
"""
from __future__ import annotations

import json
import logging
import socket
import struct
import threading
import time

log = logging.getLogger("sv241.mqtt")


def _cadena(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("!H", len(b)) + b


def _longitud(n: int) -> bytes:
    out = bytearray()
    while True:
        byte = n % 128
        n //= 128
        out.append(byte | (0x80 if n else 0))
        if not n:
            return bytes(out)


class ClienteMQTT(threading.Thread):
    def __init__(self, cfg, servicio):
        super().__init__(name="sv241-mqtt", daemon=True)
        self.cfg = cfg
        self.servicio = servicio
        self._parar = threading.Event()
        self._sock: socket.socket | None = None
        self._lock = threading.Lock()
        self.conectado = False
        self.error = ""
        self._id = 1

    # ------------------------------------------------------------ bajo nivel
    def _enviar(self, tipo: int, cuerpo: bytes) -> None:
        with self._lock:
            if self._sock:
                self._sock.sendall(bytes([tipo]) + _longitud(len(cuerpo)) + cuerpo)

    def _leer_paquete(self) -> tuple[int, bytes]:
        def leer(n):
            datos = b""
            while len(datos) < n:
                trozo = self._sock.recv(n - len(datos))
                if not trozo:
                    raise ConnectionError("conexión cerrada")
                datos += trozo
            return datos
        cab = leer(1)[0]
        mult, n = 1, 0
        while True:
            b = leer(1)[0]
            n += (b & 127) * mult
            if not b & 128:
                break
            mult *= 128
        return cab, leer(n) if n else b""

    def publicar(self, tema: str, datos: str | dict, retener: bool = False) -> None:
        if isinstance(datos, dict):
            datos = json.dumps(datos, ensure_ascii=False)
        self._enviar(0x30 | (1 if retener else 0), _cadena(tema) + datos.encode("utf-8"))

    def _suscribir(self, tema: str) -> None:
        self._id = self._id % 65535 + 1
        self._enviar(0x82, struct.pack("!H", self._id) + _cadena(tema) + b"\x00")

    def _conectar(self) -> None:
        m = self.cfg["mqtt"]
        s = socket.create_connection((m["servidor"], int(m["puerto"])), timeout=10)
        self._sock = s
        pref = m["prefijo"]
        flags = 0x02 | 0x04 | 0x20      # sesión limpia + testamento retenido
        carga = _cadena(f"sv241-{self.cfg['alpaca']['uuid'][:8]}") + _cadena(f"{pref}/disponible") + _cadena("offline")
        if m["usuario"]:
            flags |= 0x80
            carga += _cadena(m["usuario"])
            if m["clave"]:
                flags |= 0x40
                carga += _cadena(m["clave"])
        cuerpo = _cadena("MQTT") + bytes([4, flags]) + struct.pack("!H", 60) + carga
        self._enviar(0x10, cuerpo)
        tipo, resp = self._leer_paquete()
        if tipo != 0x20 or len(resp) < 2 or resp[1] != 0:
            raise ConnectionError(f"el servidor rechazó la conexión (código {resp[1] if len(resp) > 1 else '?'})")
        s.settimeout(1.0)
        self.conectado, self.error = True, ""
        self.publicar(f"{pref}/disponible", "online", retener=True)
        self._suscribir(f"{pref}/salida/+/set")
        self._suscribir(f"{pref}/secuencia/set")
        if m["home_assistant"]:
            self._anunciar()

    # ------------------------------------------------------------ Home Assistant
    def _anunciar(self) -> None:
        pref = self.cfg["mqtt"]["prefijo"]
        uid = self.cfg["alpaca"]["uuid"][:8]
        disp = {"identifiers": [f"sv241_{uid}"], "name": "SV241 Pro", "manufacturer": "SVBONY",
                "model": "SV241 Pro", "sw_version": "SV241 Control Center"}
        comun = {"availability_topic": f"{pref}/disponible", "device": disp, "state_topic": f"{pref}/estado"}
        sensores = [
            ("tension", "Tensión", "V", "voltage", "{{ value_json.tension }}"),
            ("potencia", "Potencia", "W", "power", "{{ value_json.potencia }}"),
            ("temp_ambiente", "Temperatura", "°C", "temperature", "{{ value_json.temp_ambiente }}"),
            ("temp_lente", "Temperatura lente", "°C", "temperature", "{{ value_json.temp_lente }}"),
            ("humedad", "Humedad", "%", "humidity", "{{ value_json.humedad }}"),
            ("punto_rocio", "Punto de rocío", "°C", "temperature", "{{ value_json.punto_rocio }}"),
        ]
        for clave, nombre, unidad, clase, plantilla in sensores:
            self.publicar(f"homeassistant/sensor/sv241_{uid}/{clave}/config", {
                **comun, "name": nombre, "unique_id": f"sv241_{uid}_{clave}", "unit_of_measurement": unidad,
                "device_class": clase, "value_template": plantilla}, retener=True)
        for i in range(7):
            nombre = self.servicio.nombre_canal(i)
            self.publicar(f"homeassistant/switch/sv241_{uid}/salida{i}/config", {
                **comun, "name": nombre, "unique_id": f"sv241_{uid}_salida{i}",
                "command_topic": f"{pref}/salida/{i}/set",
                "value_template": "{{ 'ON' if value_json.salidas[%d] else 'OFF' }}" % i}, retener=True)

    # ------------------------------------------------------------ órdenes
    def _orden(self, tema: str, texto: str) -> None:
        pref = self.cfg["mqtt"]["prefijo"]
        partes = tema[len(pref) + 1:].split("/")
        try:
            if partes[0] == "salida" and len(partes) == 3:
                canal = int(partes[1])
                if 0 <= canal <= 6:
                    self.servicio.fijar_salida(canal, texto.strip().upper() in ("ON", "1", "TRUE"))
            elif partes[0] == "secuencia":
                t = texto.strip().lower()
                if t == "cancelar":
                    self.servicio.cancelar_secuencia()
                elif t in ("encendido", "apagado"):
                    self.servicio.iniciar_secuencia(t)
        except Exception as e:
            log.warning("orden MQTT %s=%s: %s", tema, texto, e)

    def _estado(self) -> dict:
        snap = self.servicio.instantanea()
        d = snap.get("datos") or {}
        s = d.get("sensores", {})
        return {"conectado": snap["estado_conexion"] == "conectado", "salidas": d.get("salidas", []),
                "regulable_v": d.get("regulable_v"), "pwm1_pct": d.get("pwm1_pct"), "pwm2_pct": d.get("pwm2_pct"),
                **{k: s.get(k) for k in ("tension", "potencia", "temp_ambiente", "temp_lente", "humedad", "punto_rocio")}}

    # ------------------------------------------------------------ bucle
    def reiniciar(self) -> None:
        """Cierra la conexión para que el bucle vuelva a conectar con la configuración nueva."""
        with self._lock:
            if self._sock:
                try:
                    self._sock.close()
                except OSError:
                    pass

    def parar(self) -> None:
        self._parar.set()
        try:
            if self._sock and self.conectado:
                self.publicar(f"{self.cfg['mqtt']['prefijo']}/disponible", "offline", retener=True)
                self._enviar(0xE0, b"")
        except OSError:
            pass

    def run(self) -> None:
        while not self._parar.is_set():
            m = self.cfg["mqtt"]
            if not m["activo"] or not m["servidor"]:
                self.conectado = False
                self._parar.wait(5)
                continue
            try:
                self._conectar()
                ultimo_estado = ultimo_ping = 0.0
                while not self._parar.is_set() and self.cfg["mqtt"]["activo"]:
                    ahora = time.time()
                    if ahora - ultimo_estado >= max(2, self.cfg["mqtt"]["intervalo_s"]):
                        self.publicar(f"{m['prefijo']}/estado", self._estado())
                        ultimo_estado = ahora
                    if ahora - ultimo_ping >= 30:
                        self._enviar(0xC0, b"")
                        ultimo_ping = ahora
                    try:
                        tipo, cuerpo = self._leer_paquete()
                    except socket.timeout:
                        continue
                    if tipo & 0xF0 == 0x30:
                        n = struct.unpack("!H", cuerpo[:2])[0]
                        tema = cuerpo[2:2 + n].decode("utf-8", "replace")
                        resto = cuerpo[2 + n:]
                        if (tipo >> 1) & 3:          # QoS 1/2: saltar el identificador
                            resto = resto[2:]
                        self._orden(tema, resto.decode("utf-8", "replace"))
            except Exception as e:
                self.error = str(e)
                log.info("MQTT: %s", e)
            self.conectado = False
            with self._lock:
                if self._sock:
                    try:
                        self._sock.close()
                    except OSError:
                        pass
                    self._sock = None
            self._parar.wait(10)
