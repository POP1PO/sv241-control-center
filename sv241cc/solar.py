"""Posición del Sol y crepúsculos (algoritmo de la NOAA, sin librerías).

Precisión de alrededor de un minuto entre las latitudes ±65°, de sobra para
automatizar el equipo al anochecer. Las horas se devuelven como timestamps.
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timedelta, timezone

# Altura del centro del Sol (grados) para cada suceso
ALTURAS = {
    "sol": -0.833,       # salida / puesta (refracción + radio del disco)
    "civil": -6.0,
    "nautico": -12.0,
    "astronomico": -18.0,
}

# Sucesos que se pueden usar como disparador de una acción
SUCESOS = [
    "puesta_sol", "fin_civil", "fin_nautico", "fin_astronomico",
    "inicio_astronomico", "inicio_nautico", "inicio_civil", "salida_sol",
]


def _dia_juliano(dt: datetime) -> float:
    return dt.timestamp() / 86400.0 + 2440587.5


def posicion(ts: float, lat: float, lon: float) -> tuple[float, float]:
    """(altura, acimut) del Sol en grados para el instante ts (UTC)."""
    jd = _dia_juliano(datetime.fromtimestamp(ts, timezone.utc))
    t = (jd - 2451545.0) / 36525.0
    l0 = (280.46646 + t * (36000.76983 + 0.0003032 * t)) % 360
    m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    mr = math.radians(m)
    c = (math.sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t))
         + math.sin(2 * mr) * (0.019993 - 0.000101 * t) + math.sin(3 * mr) * 0.000289)
    lon_sol = l0 + c
    omega = 125.04 - 1934.136 * t
    lam = lon_sol - 0.00569 - 0.00478 * math.sin(math.radians(omega))
    eps0 = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * math.cos(math.radians(omega))
    decl = math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lam)))
    y = math.tan(math.radians(eps / 2)) ** 2
    l0r = math.radians(l0)
    ecu_t = 4 * math.degrees(y * math.sin(2 * l0r) - 2 * e * math.sin(mr)
                             + 4 * e * y * math.sin(mr) * math.cos(2 * l0r)
                             - 0.5 * y * y * math.sin(4 * l0r) - 1.25 * e * e * math.sin(2 * mr))
    utc = datetime.fromtimestamp(ts, timezone.utc)
    minutos = utc.hour * 60 + utc.minute + utc.second / 60
    tst = (minutos + ecu_t + 4 * lon) % 1440
    ah = math.radians(tst / 4 - 180)
    latr = math.radians(lat)
    cos_z = math.sin(latr) * math.sin(decl) + math.cos(latr) * math.cos(decl) * math.cos(ah)
    z = math.acos(max(-1.0, min(1.0, cos_z)))
    altura = 90 - math.degrees(z)
    az = math.degrees(math.atan2(math.sin(ah), math.cos(ah) * math.sin(latr) - math.tan(decl) * math.cos(latr))) + 180
    return round(altura, 2), round(az % 360, 1)


def _cruce(t0: float, t1: float, lat: float, lon: float, h: float) -> float:
    """Busca por bisección el instante entre t0 y t1 en que la altura cruza h."""
    a0 = posicion(t0, lat, lon)[0] - h
    for _ in range(30):
        tm = (t0 + t1) / 2
        am = posicion(tm, lat, lon)[0] - h
        if (am > 0) == (a0 > 0):
            t0, a0 = tm, am
        else:
            t1 = tm
        if t1 - t0 < 20:
            break
    return (t0 + t1) / 2


def sucesos_entre(desde: float, hasta: float, lat: float, lon: float) -> list[tuple[float, str]]:
    """Lista ordenada de (timestamp, suceso) entre dos instantes."""
    paso = 600.0
    res = []
    t = desde
    alt_ant = posicion(t, lat, lon)[0]
    while t < hasta:
        t2 = min(t + paso, hasta)
        alt = posicion(t2, lat, lon)[0]
        for clave, h in ALTURAS.items():
            if (alt_ant - h) * (alt - h) < 0:
                tc = _cruce(t, t2, lat, lon, h)
                baja = alt < alt_ant
                nombre = {
                    ("sol", True): "puesta_sol", ("sol", False): "salida_sol",
                    ("civil", True): "fin_civil", ("civil", False): "inicio_civil",
                    ("nautico", True): "fin_nautico", ("nautico", False): "inicio_nautico",
                    ("astronomico", True): "fin_astronomico", ("astronomico", False): "inicio_astronomico",
                }[(clave, baja)]
                res.append((tc, nombre))
        t, alt_ant = t2, alt
    return sorted(res)


def noche(lat: float, lon: float, ahora: float | None = None) -> dict:
    """Sucesos de la noche en curso o la próxima (desde el mediodía local solar)."""
    ahora = time.time() if ahora is None else ahora
    # mediodía solar aproximado de hoy (o de ayer si aún no ha amanecido)
    ref = datetime.fromtimestamp(ahora, timezone.utc)
    mediodia = datetime(ref.year, ref.month, ref.day, 12, tzinfo=timezone.utc) - timedelta(hours=lon / 15)
    if mediodia.timestamp() > ahora:
        mediodia -= timedelta(days=1)
    t0 = mediodia.timestamp()
    if ahora - t0 > 86400 - 3600:
        t0 += 86400
    lista = sucesos_entre(t0, t0 + 86400, lat, lon)
    d = {nombre: ts for ts, nombre in lista}
    alt, az = posicion(ahora, lat, lon)
    if alt > -0.833:
        fase = "dia"
    elif alt > -6:
        fase = "civil"
    elif alt > -12:
        fase = "nautico"
    elif alt > -18:
        fase = "astronomico"
    else:
        fase = "noche"
    return {"sucesos": d, "altura": alt, "acimut": az, "fase": fase}
