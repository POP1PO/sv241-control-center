"""Configuracion persistente (JSON) de SV241 Control Center."""
from __future__ import annotations

import copy
import json
import os
import sys
import threading
import uuid
from pathlib import Path

from .solar import SUCESOS as SUCESOS_SOL

ACCIONES_AUTO = ["encendido", "apagado", "calentador_on", "calentador_off", "nina"]

NOMBRES_CANALES = ["DC1", "DC2", "DC3", "DC4", "DC5", "USB-C + USB 1/2", "USB 3/4/5",
                   "Salida regulable", "PWM1", "PWM2"]

POR_DEFECTO = {
    "primer_inicio": True,
    "idioma": "es",              # "es" (por defecto) o "en"
    "logo": "energia",           # "energia" (por defecto), "luna" u "observatorio"
    "puerto": "auto",            # "auto" (busca CH340), "COMxx" o "SIMULADOR"
    "baudios": 115200,
    "intervalo_s": 2,
    # Las ordenes (CMD 01) aun no estan confirmadas en la caja real:
    # hasta confirmarlas, con el SV241 real el panel solo LEE.
    "permitir_escritura_real": True,  # ya no se usa: protocolo comprobado
    "canales": [
        {"nombre": "Montura", "visible": True},
        {"nombre": "Cámara principal", "visible": True},
        {"nombre": "Libre", "visible": True},
        {"nombre": "Libre", "visible": True},
        {"nombre": "Libre", "visible": True},
        {"nombre": "Enfocador + montura", "visible": True},
        {"nombre": "Cámaras", "visible": True},
        {"nombre": "Ventilador", "visible": True},
        {"nombre": "Banda antirrocío cámara", "visible": True},
        {"nombre": "Libre", "visible": True},
    ],
    "web": {"puerto": 8241, "solo_este_pc": False, "abrir_navegador": True},
    # 11112 para no chocar con el driver de la PwrBox5 (11111) si están en el mismo PC
    "alpaca": {"activo": True, "puerto": 11112, "discovery": True,
               "solo_este_pc": False, "uuid": ""},
    "calentador": {
        "auto": False,
        "canal": 8,              # 8 = PWM1, 9 = PWM2
        "margen_c": 3.0,         # grados por encima del punto de rocio
        "ganancia_pct_c": 25.0,  # % de potencia por cada grado que falte
        "min_pct": 0,
        "max_pct": 100,
    },
    "registro": {"activo": True, "intervalo_s": 60, "dias_guardar": 30},
    # Abrir N.I.N.A. cuando el equipo ya tiene corriente (al terminar la secuencia de inicio)
    "nina": {
        "abrir_al_iniciar": False,
        "ruta": r"C:\Program Files\N.I.N.A. - Nighttime Imaging 'N' Astronomy\NINA.exe",
        "espera_s": 10,             # segundos tras encender el equipo, para que Windows lo detecte
        "perfil_id": "",            # opcional: Opciones › General de N.I.N.A.
        "secuencia": "",            # opcional: archivo .json de secuencia avanzada
        "ejecutar_secuencia": False,
        "espera_max_s": 180,        # si el SV241 no conecta, abrir N.I.N.A. igualmente tras este tiempo
    },
    # Lugar de observación: para la puesta de sol y los crepúsculos (y el mapa)
    "ubicacion": {"lat": 0.0, "lon": 0.0, "alt": 0.0, "desde_gps": True},
    # GPS por USB (VK-172 u otro NMEA) o reenviado por el módulo de sensores
    "gps": {"puerto": "", "baudios": 9600, "ajustar_hora": False},
    # Módulo ESP32 + MPU6050: inclinómetro y detector de movimiento
    "modulo": {"puerto": "", "baudios": 115200, "umbral_mg": 50.0, "eje": "x", "cero": 0.0},
    # Acciones automáticas según el Sol: suceso + minutos de desfase (negativo = antes)
    "automatizacion": {"activo": False, "reglas": [
        {"suceso": "fin_civil", "desfase_min": 0, "accion": "encendido"},
        {"suceso": "inicio_civil", "desfase_min": 0, "accion": "apagado"},
    ]},
    "mqtt": {"activo": False, "servidor": "", "puerto": 1883, "usuario": "", "clave": "",
             "prefijo": "sv241", "home_assistant": True, "intervalo_s": 10},
    "actualizaciones": {"comprobar": True},
    # Vigilante: vuelve a abrir el programa si se cierra solo o deja de responder (.exe)
    "vigilante": {"activo": True},
    # Secuencias: pasos en orden. canal 0-6 -> valor 1/0 (encender/apagar),
    # canal 7 -> voltios, canales 8-9 -> %. espera_s = segundos antes del siguiente paso.
    "secuencias": {
        "encendido": {
            "al_iniciar": True,            # al arrancar el programa (con Windows)
            "al_conectar_alpaca": False,   # cuando N.I.N.A. conecta el Switch Alpaca
            "pasos": [
                {"canal": 5, "valor": 1, "espera_s": 2},   # USB-C + USB 1/2 (enfocador, montura)
                {"canal": 6, "valor": 1, "espera_s": 5},   # USB 3/4/5 (cámaras)
                {"canal": 0, "valor": 1, "espera_s": 3},   # DC1 montura
                {"canal": 1, "valor": 1, "espera_s": 0},   # DC2 cámara principal
            ],
        },
        "apagado": {
            "pasos": [
                {"canal": 1, "valor": 0, "espera_s": 3},
                {"canal": 0, "valor": 0, "espera_s": 2},
                {"canal": 6, "valor": 0, "espera_s": 1},
                {"canal": 5, "valor": 0, "espera_s": 0},
            ],
        },
    },
}


def carpeta_datos() -> Path:
    base = os.environ.get("APPDATA")
    if base:
        p = Path(base) / "SV241ControlCenter"
    else:
        p = Path.home() / ".sv241controlcenter"
    if "--portable" in sys.argv:
        p = Path(sys.argv[0]).resolve().parent / "datos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _mezclar(defecto, actual):
    """Completa 'actual' con las claves que falten de 'defecto'."""
    if isinstance(defecto, dict) and isinstance(actual, dict):
        r = {}
        for k, v in defecto.items():
            r[k] = _mezclar(v, actual[k]) if k in actual else copy.deepcopy(v)
        return r
    if isinstance(defecto, list):
        return copy.deepcopy(actual) if isinstance(actual, list) else copy.deepcopy(defecto)
    return actual if type(actual) is type(defecto) or (
        isinstance(defecto, float) and isinstance(actual, int)) else copy.deepcopy(defecto)


def _normalizar(d: dict) -> dict:
    """Asegura 10 canales completos y pasos de secuencia validos."""
    canales = d.get("canales", [])
    d["canales"] = [_mezclar(POR_DEFECTO["canales"][i], canales[i] if i < len(canales) and isinstance(canales[i], dict) else {})
                    for i in range(len(NOMBRES_CANALES))]
    for nombre in ("encendido", "apagado"):
        pasos = []
        for p in d["secuencias"][nombre].get("pasos", []):
            try:
                canal = int(p["canal"])
                if 0 <= canal <= 9:
                    pasos.append({"canal": canal, "valor": float(p["valor"]),
                                  "espera_s": max(0.0, min(600.0, float(p.get("espera_s", 0))))})
            except (KeyError, TypeError, ValueError):
                continue
        d["secuencias"][nombre]["pasos"] = pasos[:30]
    reglas = []
    for r in d["automatizacion"].get("reglas", []):
        try:
            if r["suceso"] in SUCESOS_SOL and r["accion"] in ACCIONES_AUTO:
                reglas.append({"suceso": r["suceso"], "accion": r["accion"],
                               "desfase_min": max(-600, min(600, int(r.get("desfase_min", 0))))})
        except (KeyError, TypeError, ValueError):
            continue
    d["automatizacion"]["reglas"] = reglas[:20]
    m = d["modulo"]
    if m["eje"] not in ("x", "y", "z", "-x", "-y", "-z"):
        m["eje"] = "x"
    m["umbral_mg"] = max(5.0, min(2000.0, m["umbral_mg"]))
    if d["logo"] not in ("energia", "luna", "observatorio"):
        d["logo"] = "energia"
    u = d["ubicacion"]
    u["lat"] = max(-90.0, min(90.0, u["lat"]))
    u["lon"] = max(-180.0, min(180.0, u["lon"]))
    return d


class Config:
    def __init__(self, ruta: Path | None = None):
        self.ruta = ruta or carpeta_datos() / "config.json"
        self._lock = threading.Lock()
        self.datos = copy.deepcopy(POR_DEFECTO)
        if self.ruta.exists():
            try:
                self.datos = _normalizar(_mezclar(POR_DEFECTO, json.loads(self.ruta.read_text(encoding="utf-8"))))
            except (OSError, ValueError):
                copia = self.ruta.with_suffix(".json.danado")
                self.ruta.replace(copia)
        if not self.datos["alpaca"]["uuid"]:
            self.datos["alpaca"]["uuid"] = str(uuid.uuid4())
        self.guardar()

    def __getitem__(self, k):
        return self.datos[k]

    def copia(self) -> dict:
        with self._lock:
            return copy.deepcopy(self.datos)

    def actualizar(self, nuevos: dict) -> dict:
        """Mezcla los valores recibidos (desde el panel) y guarda."""
        with self._lock:
            base = copy.deepcopy(self.datos)
            for k, v in nuevos.items():
                if k not in POR_DEFECTO:
                    continue
                if isinstance(base.get(k), dict) and isinstance(v, dict):
                    base[k].update({kk: vv for kk, vv in v.items() if kk != "uuid"})
                else:
                    base[k] = v
            self.datos = _normalizar(_mezclar(POR_DEFECTO, base))
            self.datos["alpaca"]["uuid"] = self.datos["alpaca"]["uuid"] or str(uuid.uuid4())
        self.guardar()
        return self.copia()

    def guardar(self) -> None:
        tmp = self.ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.datos, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.ruta)
