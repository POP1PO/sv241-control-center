"""Idioma de SV241 Control Center: español por defecto, inglés opcional.

Los textos se escriben en español en el código y se envuelven en _():
    _("Conectando a {puerto}…", puerto=p)
Si el idioma configurado es inglés, se usa la traducción de EN (misma
plantilla con los mismos {campos}); si falta, se queda el español.
"""
from __future__ import annotations

_cfg = None


def configurar(cfg) -> None:
    """Recibe la Config para leer el idioma en cada momento."""
    global _cfg
    _cfg = cfg


def idioma() -> str:
    try:
        return "en" if _cfg is not None and _cfg["idioma"] == "en" else "es"
    except Exception:
        return "es"


def _(texto: str, **campos) -> str:
    if idioma() == "en":
        texto = EN.get(texto, texto)
    return texto.format(**campos) if campos else texto


def palabra(es: str) -> str:
    """Traduce una palabra suelta (nombres de secuencias, estados…)."""
    return _(es)


EN = {
    # --- palabras sueltas ---
    "encendido": "power-on",
    "apagado": "power-off",
    "encendida": "on",
    "apagada": "off",
    "activado": "enabled",
    "desactivado": "disabled",
    "conectado": "connected",
    "desconectado": "disconnected",
    "manual": "manual",
    "automático": "automatic",
    "sin datos de sensores": "no sensor data",
    "automático (solo cálculo: escritura bloqueada)": "automatic (calculation only: commands blocked)",
    "Salida regulable": "Adjustable output",
    "Libre": "Free",
    # --- servicio ---
    "Sin iniciar": "Not started",
    "El equipo no estuvo listo a tiempo: se abre N.I.N.A. igualmente":
        "The equipment wasn't ready in time: opening N.I.N.A. anyway",
    "Equipo encendido: N.I.N.A. se abrirá en {s} s": "Equipment on: N.I.N.A. will open in {s} s",
    "No se pudo abrir N.I.N.A.: {e}": "N.I.N.A. could not be opened: {e}",
    "Puerto cerrado ({p})": "Port closed ({p})",
    "No se encuentra ningún puerto CH340. Elige el puerto en Ajustes.":
        "No CH340 port found. Choose the port in Settings.",
    "Conectando a {p}…": "Connecting to {p}…",
    "Conectado: {d}": "Connected: {d}",
    "Secuencia de encendido al iniciar: {e}": "Power-on sequence at startup: {e}",
    "Se perdió la conexión con el SV241": "The connection with the SV241 was lost",
    "Error de lectura: {e}": "Read error: {e}",
    "Calentador: no se pudo ajustar ({e})": "Heater: could not be adjusted ({e})",
    "El SV241 no está conectado": "The SV241 is not connected",
    "Escritura bloqueada: el protocolo de órdenes aún no está confirmado. Actívala en Ajustes cuando lo confirmes.":
        "Commands blocked: the command protocol isn't confirmed yet. Enable them in Settings once you confirm it.",
    "Escritura bloqueada: el protocolo de órdenes aún no está confirmado.":
        "Commands blocked: the command protocol isn't confirmed yet.",
    "Canal fuera de rango": "Channel out of range",
    "Canal PWM no valido": "Invalid PWM channel",
    "Calentador automático desactivado por ajuste manual": "Automatic heater disabled by manual adjustment",
    "Calentador automático {estado}": "Automatic heater {estado}",
    "{canal}: {estado}": "{canal}: {estado}",
    "Secuencia desconocida": "Unknown sequence",
    "Ya hay una secuencia en marcha ({n})": "A sequence is already running ({n})",
    "La secuencia de {n} no tiene pasos (Ajustes › Secuencias)":
        "The {n} sequence has no steps (Settings › Sequences)",
    "Secuencia de {n}: inicio ({k} pasos)": "{n} sequence: start ({k} steps)",
    "Secuencia de {n}: cancelada": "{n} sequence: cancelled",
    "Paso {n}/{t}: {c}": "Step {n}/{t}: {c}",
    "Secuencia de {n}: paso {k} falló ({e}); se detiene": "{n} sequence: step {k} failed ({e}); stopping",
    "Paso {n}/{t} hecho · esperando {s} s": "Step {n}/{t} done · waiting {s} s",
    "Secuencia de {n}: terminada": "{n} sequence: finished",
    "Empezando…": "Starting…",
    "{p} ya está en uso por la aplicación y responde.": "{p} is already in use by the application and responds.",
    "{p} responde como un SV241 ({n} de 7 salidas encendidas).": "{p} responds as an SV241 ({n} of 7 outputs on).",
    "No se pudo escribir el registro: {e}": "The log could not be written: {e}",
    "Puerto cambiado a {p}: reconectando": "Port changed to {p}: reconnecting",
    "Panel web en {url}": "Web panel at {url}",
    "Falta '{c}'": "Missing '{c}'",
    "Ruta desconocida {r}": "Unknown path {r}",
    "JSON no válido": "Invalid JSON",
    "Error interno: {e}": "Internal error: {e}",
    # --- dispositivo ---
    "Falta pyserial: instala con  pip install pyserial": "pyserial is missing: install it with  pip install pyserial",
    "{p} · {b} baudios": "{p} · {b} baud",
    "No se pudo abrir {p}: {e}. ¿Esta abierto N.I.N.A., el driver ASCOM o la app de SVBONY?":
        "{p} could not be opened: {e}. Is N.I.N.A., the ASCOM driver or the SVBONY app open?",
    "{p} se abrio pero no contesta como un SV241 ({e})": "{p} opened but doesn't answer like an SV241 ({e})",
    "No conectado": "Not connected",
    "Error de comunicacion: {e}": "Communication error: {e}",
    "Sin respuesta al comando 0x{c}": "No answer to command 0x{c}",
    "Simulador (sin SV241 conectado)": "Simulator (no SV241 connected)",
    "Comando desconocido 0x{c}": "Unknown command 0x{c}",
    # --- N.I.N.A. ---
    "No se encuentra N.I.N.A. en: {r}": "N.I.N.A. not found at: {r}",
    "No se encuentra el archivo de secuencia: {s}": "Sequence file not found: {s}",
    "N.I.N.A. ya estaba abierto: no se abre otra vez": "N.I.N.A. was already open: not opening it again",
    "No se encuentra N.I.N.A. en {r}": "N.I.N.A. not found at {r}",
    "N.I.N.A. abierto": "N.I.N.A. opened",
    "N.I.N.A. abierto con la secuencia {s}": "N.I.N.A. opened with the sequence {s}",
    "N.I.N.A. encontrado": "N.I.N.A. found",
    # --- Alpaca ---
    "Tensión de entrada (V)": "Input voltage (V)",
    "Temperatura ambiente (°C)": "Ambient temperature (°C)",
    "Humedad (%)": "Humidity (%)",
    "Punto de rocío (°C)": "Dew point (°C)",
    "Temperatura lente (°C)": "Lens temperature (°C)",
    "Id {i} fuera de rango (0-{m})": "Id {i} out of range (0-{m})",
    "El cliente no está conectado (Connected = False)": "The client is not connected (Connected = False)",
    "El cliente no está conectado": "The client is not connected",
    "SV241 no disponible: {m}": "SV241 not available: {m}",
    "Calentador automático (rocío)": "Automatic heater (dew)",
    "Secuencia de {n}": "{n} sequence",
    "Salida {c} del SV241 (encendido/apagado)": "SV241 output {c} (on/off)",
    "Salida regulable del SV241 en voltios (0-15,3 V)": "SV241 adjustable output in volts (0-15.3 V)",
    "{c} del SV241 en % (0-100)": "SV241 {c} in % (0-100)",
    "Control automático del calentador según el punto de rocío": "Automatic heater control based on the dew point",
    "Ejecuta la secuencia de {n} configurada en el panel (1 mientras se ejecuta)":
        "Runs the {n} sequence configured in the panel (1 while it runs)",
    "Sensor de solo lectura: {n}": "Read-only sensor: {n}",
    "Sin lectura de {c}": "No reading for {c}",
    "El interruptor {i} es de solo lectura": "Switch {i} is read-only",
    "Valor {v} fuera de rango ({mn}-{mx})": "Value {v} out of range ({mn}-{mx})",
    "Este interruptor no se puede renombrar": "This switch can't be renamed",
    "Valor booleano no válido: {t}": "Invalid boolean value: {t}",
    "Switch Alpaca escuchando en {h}:{p}": "Alpaca Switch listening on {h}:{p}",
    "Alpaca discovery no disponible ({e})": "Alpaca discovery not available ({e})",
    "Alpaca discovery activo (UDP {p})": "Alpaca discovery active (UDP {p})",
    "Parámetros no válidos": "Invalid parameters",
    "Ruta desconocida: {r}": "Unknown path: {r}",
    "Falta el parámetro {e}": "Missing parameter {e}",
    "Método desconocido: {v} {m}": "Unknown method: {v} {m}",
    "Id no válido: {i}": "Invalid Id: {i}",
    "{c} no válido: {v}": "Invalid {c}: {v}",
    "Switch Alpaca para la caja de alimentación SVBONY SV241 Pro": "Alpaca Switch for the SVBONY SV241 Pro power box",
    "No hay acciones propias": "There are no custom actions",
    "Cliente Alpaca {estado}": "Alpaca client {estado}",
    "Secuencia al conectar N.I.N.A.: {e}": "Sequence when N.I.N.A. connects: {e}",
    "{q} no está implementado": "{q} is not implemented",
    # --- programa / instalación ---
    "Programa cerrado desde el panel": "Program closed from the panel",
    "Arranque con Windows activado": "Start with Windows enabled",
    "Arranque con Windows desactivado": "Start with Windows disabled",
    "el arranque automático solo se puede configurar en Windows": "start with Windows can only be set up on Windows",
    "SV241 Control Center desinstalado": "SV241 Control Center uninstalled",
    "no se puede sustituir el programa instalado (¿sigue abierto?)": "the installed program can't be replaced (is it still open?)",
    "Abre el panel del SV241": "Opens the SV241 panel",
    "SV241 Control Center está instalado y funcionando en segundo plano.\n\n"
    "Se iniciará solo con Windows. En N.I.N.A. lo encontrarás en Equipo > Interruptor > SV241 Pro (Alpaca).\n\n"
    "El panel web, si lo quieres ver, está en el menú Inicio: «SV241 Control Center».":
        "SV241 Control Center is installed and running in the background.\n\n"
        "It will start with Windows. In N.I.N.A. you'll find it under Equipment > Switch > SV241 Pro (Alpaca).\n\n"
        "The web panel, if you want it, is in the Start menu: “SV241 Control Center”.",
    "No se pudo instalar SV241 Control Center:\n{e}": "SV241 Control Center could not be installed:\n{e}",
    "Movimiento detectado: {mg} mg": "Motion detected: {mg} mg",
    "Automático ({s}): {a}": "Automatic ({s}): {a}",
    "La acción automática falló: {e}": "The automatic action failed: {e}",
    "Puesta de sol": "Sunset", "Fin del crepúsculo civil": "End of civil twilight",
    "Fin del crepúsculo náutico": "End of nautical twilight", "Fin del crepúsculo astronómico": "End of astronomical twilight",
    "Inicio del crepúsculo astronómico": "Start of astronomical twilight", "Inicio del crepúsculo náutico": "Start of nautical twilight",
    "Inicio del crepúsculo civil": "Start of civil twilight", "Salida del sol": "Sunrise",
    "secuencia de encendido": "power-on sequence", "secuencia de apagado": "power-off sequence",
    "activar el calentador automático": "enable the automatic heater", "desactivar el calentador automático": "disable the automatic heater",
    "abrir N.I.N.A.": "open N.I.N.A.",
    "El GPS todavía no tiene posición ni hora": "The GPS doesn't have a position or time yet",
    "Ajustar la hora solo funciona en Windows": "Setting the clock only works on Windows",
    "Hora de Windows ajustada con el GPS": "Windows clock set from the GPS",
    "Windows no deja cambiar la hora: abre el programa como administrador": "Windows won't allow changing the clock: run the program as administrator",
    "El módulo de sensores no está enviando datos": "The sensor module isn't sending data",
    "No disponible": "Not available",
}
