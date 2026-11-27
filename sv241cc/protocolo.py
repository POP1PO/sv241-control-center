"""Protocolo serie del SVBONY SV241 Pro.

DEDUCIDO del programa oficial "SVBONY HUB CONTROL V1.5" (SerialControlApp.dll).
NO es documentacion oficial y esta PENDIENTE DE CONFIRMAR con sv241_prueba.py.

Trama de orden (6 bytes):  24 06 CMD P1 P2 CHK
CHK = suma de los 5 primeros bytes; si pasa de 255, modulo 255.

CMD 01  activar/ajustar canal: P1 = canal, P2 = valor
        canales 0-4 DC1-DC5, 5 USB-C+USB1/2, 6 USB3/4/5 (P2 = 0/1)
        canal 7 salida regulable (P2 = 0-253 -> 0-15,3 V)
        canales 8 y 9 PWM1 y PWM2 (P2 = 0-255)
CMD 08  estado (respuesta de 14 bytes)
CMD 03-07  tension, temp. lente, temp. ambiente, humedad, potencia
        (respuesta de 8 bytes: entero big-endian con signo / 100)
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

CABECERA = 0x24

CMD_CANAL = 0x01
CMD_ESTADO = 0x08
CMD_TENSION = 0x03
CMD_TEMP_LENTE = 0x04
CMD_TEMP_AMBIENTE = 0x05
CMD_HUMEDAD = 0x06
CMD_POTENCIA = 0x07

LONG_ESTADO = 14
LONG_SENSOR = 8

N_INTERRUPTORES = 7          # canales 0-6 (encendido/apagado)
CANAL_REGULABLE = 7
CANAL_PWM1 = 8
CANAL_PWM2 = 9

REGULABLE_MAX_BRUTO = 253
REGULABLE_MAX_V = 15.3
PWM_MAX_BRUTO = 255

SENSORES = {
    CMD_TENSION: "tension",
    CMD_TEMP_LENTE: "temp_lente",
    CMD_TEMP_AMBIENTE: "temp_ambiente",
    CMD_HUMEDAD: "humedad",
    CMD_POTENCIA: "potencia",
}


class ErrorProtocolo(Exception):
    pass


def checksum(datos: bytes) -> int:
    s = sum(datos)
    return s % 255 if s > 255 else s


def trama(cmd: int, p1: int = 0, p2: int = 0) -> bytes:
    if not (0 <= p1 <= 255 and 0 <= p2 <= 255):
        raise ValueError("Parametros fuera de rango (0-255)")
    base = bytes([CABECERA, 0x06, cmd, p1, p2])
    return base + bytes([checksum(base)])


def checksum_ok(resp: bytes) -> bool:
    return len(resp) >= 3 and resp[-1] == checksum(resp[:-1])


@dataclass
class Estado:
    salidas: list[bool] = field(default_factory=lambda: [False] * N_INTERRUPTORES)
    regulable: int = 0      # 0-253
    pwm1: int = 0           # 0-255
    pwm2: int = 0           # 0-255


def interpretar_estado(resp: bytes) -> Estado:
    if len(resp) != LONG_ESTADO or resp[0] != CABECERA or resp[2] != CMD_ESTADO:
        raise ErrorProtocolo(f"Respuesta de estado no valida: {resp.hex(' ')}")
    return Estado(
        salidas=[bool(b) for b in resp[3:3 + N_INTERRUPTORES]],
        regulable=resp[10],
        pwm1=resp[11],
        pwm2=resp[12],
    )


def interpretar_sensor(cmd: int, resp: bytes) -> float:
    if len(resp) != LONG_SENSOR or resp[0] != CABECERA or resp[2] != cmd:
        raise ErrorProtocolo(f"Respuesta de sensor 0x{cmd:02x} no valida: {resp.hex(' ')}")
    return struct.unpack(">i", resp[3:7])[0] / 100


def bruto_a_voltios(bruto: int) -> float:
    return bruto * REGULABLE_MAX_V / REGULABLE_MAX_BRUTO


def voltios_a_bruto(v: float) -> int:
    return max(0, min(REGULABLE_MAX_BRUTO, round(v * REGULABLE_MAX_BRUTO / REGULABLE_MAX_V)))


def pct_a_pwm(pct: float) -> int:
    return max(0, min(PWM_MAX_BRUTO, round(pct * PWM_MAX_BRUTO / 100)))


def pwm_a_pct(bruto: int) -> float:
    return bruto * 100 / PWM_MAX_BRUTO
