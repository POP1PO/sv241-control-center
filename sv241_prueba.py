"""
sv241_prueba.py - Prueba de comunicacion con el SVBONY SV241 Pro (solo lectura)
Autor: Roberto Ferrando

Protocolo deducido del programa oficial "SVBONY HUB CONTROL V1.5"
(SerialControlApp.dll). NO es documentacion oficial: este script solo
LEE datos (estado y sensores) para comprobar que el protocolo es correcto.
No enciende ni apaga ninguna salida.

Requisitos:  Python 3.10 o superior,  pip install pyserial
Uso:         python sv241_prueba.py            (busca el puerto CH340)
             python sv241_prueba.py COM49      (puerto concreto)

IMPORTANTE: cierra N.I.N.A. y el programa de SVBONY antes de ejecutarlo;
el puerto COM solo lo puede usar un programa a la vez.
"""
import struct
import sys
import time

import serial
import serial.tools.list_ports

BAUDIOS = 115200
ESPERA_ARRANQUE = 2.0   # segundos tras abrir el puerto (por si la placa se reinicia)
CABECERA = 0x24

# Comandos deducidos
CMD_ESTADO = 0x08
SENSORES = {
    0x03: ("Tension de entrada", "V"),
    0x04: ("Temperatura sonda lente", "°C"),
    0x05: ("Temperatura ambiente", "°C"),
    0x06: ("Humedad", "%"),
    0x07: ("Potencia (valor bruto)", ""),
}
CANALES = ["DC1", "DC2", "DC3", "DC4", "DC5", "USB-C+USB1/2", "USB3/4/5"]


def checksum(datos: bytes) -> int:
    """Suma de los bytes; si pasa de 255, modulo 255 (segun lo deducido)."""
    s = sum(datos)
    return s % 255 if s > 255 else s


def trama(cmd: int, p1: int = 0, p2: int = 0) -> bytes:
    base = bytes([CABECERA, 0x06, cmd, p1, p2])
    return base + bytes([checksum(base)])


def buscar_puerto() -> str | None:
    for p in serial.tools.list_ports.comports():
        if "CH340" in (p.description or "").upper():
            return p.device
    return None


def pedir(ser: serial.Serial, cmd: int, n_resp: int) -> tuple[bytes, bytes]:
    """Envia el comando y devuelve (respuesta, bytes_basura_previos).

    Se sincroniza con la cabecera 0x24 para no fallar si llegan bytes
    sueltos antes de la respuesta (p. ej. mensajes de arranque).
    """
    ser.reset_input_buffer()
    ser.write(trama(cmd))
    ser.flush()
    basura = bytearray()
    limite = time.time() + 1.5
    while time.time() < limite:
        b = ser.read(1)
        if not b:
            break
        if b[0] == CABECERA:
            return b + ser.read(n_resp - 1), bytes(basura)
        basura += b
    return b"", bytes(basura)


def info_trama(r: bytes) -> str:
    """Datos para confirmar el protocolo: byte de longitud y checksum."""
    if len(r) < 3:
        return ""
    chk_ok = r[-1] == checksum(r[:-1])
    return f"[byte2=0x{r[1]:02x}, CHK {'OK' if chk_ok else 'NO coincide'}]"


def abrir(puerto: str) -> serial.Serial:
    ser = serial.Serial()
    ser.port = puerto
    ser.baudrate = BAUDIOS
    ser.timeout = 0.5
    # Evita, en lo posible, que la placa se reinicie al abrir el puerto
    ser.dtr = False
    ser.rts = False
    ser.open()
    time.sleep(ESPERA_ARRANQUE)
    previo = ser.read(ser.in_waiting or 0)
    if previo:
        print(f"  (Al abrir llegaron {len(previo)} bytes sin pedirlos: {previo[:64].hex(' ')}"
              f"{' ...' if len(previo) > 64 else ''})")
    ser.reset_input_buffer()
    return ser


def main() -> None:
    puerto = sys.argv[1] if len(sys.argv) > 1 else buscar_puerto()
    if not puerto:
        print("No encuentro un puerto CH340. Indica el puerto: python sv241_prueba.py COMxx")
        print("Puertos disponibles:")
        for p in serial.tools.list_ports.comports():
            print(f"  {p.device}: {p.description}")
        return

    print(f"Python {sys.version.split()[0]} | pyserial {serial.__version__}")
    print(f"Conectando a {puerto} a {BAUDIOS} baudios...")
    try:
        ser = abrir(puerto)
    except serial.SerialException as e:
        print(f"No se pudo abrir {puerto}: {e}")
        print("¿Esta abierto N.I.N.A. o el programa de SVBONY?")
        return

    with ser:
        # Estado de salidas
        r, basura = pedir(ser, CMD_ESTADO, 14)
        print(f"\n[Estado] respuesta ({len(r)} bytes): {r.hex(' ')} {info_trama(r)}")
        if basura:
            print(f"  bytes previos descartados: {basura.hex(' ')}")
        if len(r) == 14 and r[2] == CMD_ESTADO:
            for i, nombre in enumerate(CANALES):
                print(f"  {nombre:14s}: {'ENCENDIDA' if r[3 + i] else 'apagada'}")
            print(f"  Salida regulable: {r[10] * 15.3 / 253:.2f} V (valor {r[10]})")
            print(f"  PWM1: {r[11]}   PWM2: {r[12]}  (0-255)")
        else:
            print("  Respuesta inesperada: el protocolo puede no coincidir.")

        # Sensores
        print("\n[Sensores]")
        for cmd, (nombre, unidad) in SENSORES.items():
            r, basura = pedir(ser, cmd, 8)
            extra = f"  previos: {basura.hex(' ')}" if basura else ""
            if len(r) == 8 and r[2] == cmd:
                bruto = struct.unpack(">i", r[3:7])[0]
                print(f"  {nombre:26s}: {bruto / 100:.2f} {unidad}   "
                      f"({r.hex(' ')}) {info_trama(r)}{extra}")
            else:
                print(f"  {nombre:26s}: sin respuesta valida ({r.hex(' ')}){extra}")

    print("\nPrueba terminada. Mandame esta salida para confirmar el protocolo.")


if __name__ == "__main__":
    main()
