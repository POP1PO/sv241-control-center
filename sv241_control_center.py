"""SV241 Control Center - arranque.

Autor: Roberto Ferrando

Uso:
    python sv241_control_center.py              (normal)
    python sv241_control_center.py --simulador  (sin la caja: datos simulados)
    python sv241_control_center.py --portable   (guarda config y registros junto al programa)
    python sv241_control_center.py --sin-navegador
    python sv241_control_center.py --inicio     (arranque con Windows: segundo plano, sin navegador)
    python sv241_control_center.py --panel      (abre el panel; si ya está en marcha, solo eso)

El .exe (SV241ControlCenter.exe) se instala solo al abrirlo la primera vez:
se copia a %LOCALAPPDATA%/Programs/SV241ControlCenter, se añade al arranque de
Windows y al menú Inicio y se queda funcionando en segundo plano.

Requisitos: Python 3.10+, y para la caja real:  pip install pyserial
"""
from __future__ import annotations

import logging
import signal
import socket
import sys
import threading
import time
import webbrowser

from sv241cc import AUTOR, NOMBRE_APP, VERSION
from sv241cc import i18n
from sv241cc import instalacion as inst
from sv241cc.actualizaciones import Actualizaciones
from sv241cc.alpaca import ServidorAlpaca
from sv241cc.config import Config, carpeta_datos
from sv241cc.dispositivo import HAY_PYSERIAL, PUERTO_SIMULADOR
from sv241cc.mqtt import ClienteMQTT
from sv241cc.servicio import Servicio
from sv241cc.web import ServidorWeb


def configurar_log() -> None:
    carpeta = carpeta_datos()
    manejadores = [logging.FileHandler(carpeta / "sv241.log", encoding="utf-8")]
    if sys.stdout is not None:          # el .exe sin ventana no tiene consola
        manejadores.append(logging.StreamHandler(sys.stdout))
    else:
        sys.stdout = sys.stderr = open(carpeta / "sv241_salida.log", "a", encoding="utf-8", buffering=1)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
        handlers=manejadores,
    )


def ip_local() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no envia nada: solo elige la interfaz
            return s.getsockname()[0]
    except OSError:
        return None


def vigilar(cfg, log) -> int:
    """Proceso vigilante (solo en el .exe): arranca el programa como proceso hijo y lo
    vuelve a abrir si se cierra con error o deja de responder. Un cierre normal
    (botón «Cerrar el programa», Desinstalar) termina también el vigilante."""
    import subprocess
    import urllib.request

    args = [a for a in sys.argv[1:]]
    url = f"http://127.0.0.1:{cfg['web']['puerto']}/api/salud"
    reinicios: list[float] = []
    while True:
        hijo = subprocess.Popen([sys.executable, *args, "--trabajador"])
        args = [a for a in args if a != "--panel"]      # el panel solo se abre la primera vez
        inicio, fallos = time.time(), 0
        while True:
            try:
                codigo = hijo.wait(timeout=15)
                break
            except subprocess.TimeoutExpired:
                pass
            if time.time() - inicio < 90:           # tiempo para arrancar
                continue
            try:
                with urllib.request.urlopen(url, timeout=10) as r:
                    r.read()
                fallos = 0
            except Exception:
                fallos += 1
                log.warning("Vigilante: el programa no responde (%d)", fallos)
                if fallos >= 4:                     # un minuto sin responder
                    log.error("Vigilante: el programa se ha colgado; se vuelve a abrir")
                    hijo.kill()
                    hijo.wait()
                    codigo = -1
                    break
        if codigo == 0:
            return 0
        ahora = time.time()
        reinicios = [t for t in reinicios if ahora - t < 600] + [ahora]
        if len(reinicios) > 5:
            log.error("Vigilante: demasiados cierres seguidos; se deja de reintentar")
            return 1
        log.warning("Vigilante: el programa se cerró (código %s); se vuelve a abrir", codigo)
        time.sleep(5)


def main() -> int:
    configurar_log()
    log = logging.getLogger("sv241")
    log.info("%s %s · %s", NOMBRE_APP, VERSION, AUTOR)
    cfg = Config()
    i18n.configurar(cfg)
    log.info("Configuración: %s", cfg.ruta)
    arg = set(sys.argv[1:])
    url = f"http://localhost:{cfg['web']['puerto']}/"

    # .exe descargado (no instalado): se instala solo y se queda en marcha.
    if inst.FROZEN and inst.es_windows() and not inst.instalado_aqui() \
            and not arg & {"--no-instalar", "--portable", "--simulador"}:
        try:
            inst.instalar(cfg["web"]["puerto"])
            inst.mensaje(i18n._(
                "SV241 Control Center está instalado y funcionando en segundo plano.\n\n"
                "Se iniciará solo con Windows. En N.I.N.A. lo encontrarás en Equipo > Interruptor > SV241 Pro (Alpaca).\n\n"
                "El panel web, si lo quieres ver, está en el menú Inicio: «SV241 Control Center»."))
        except Exception as e:
            inst.mensaje(i18n._("No se pudo instalar SV241 Control Center:\n{e}", e=e), error=True)
        return 0

    # Ya está en marcha (p. ej. arrancó con Windows): como mucho, abrir el panel.
    if inst.otra_copia(cfg["web"]["puerto"]):
        if "--panel" in arg or not arg & {"--inicio", "--sin-navegador"}:
            webbrowser.open(url)
        log.info("Ya estaba en marcha: %s", url)
        return 0

    if inst.FROZEN and inst.es_windows() and cfg["vigilante"]["activo"] and "--trabajador" not in arg:
        log.info("Vigilante en marcha")
        return vigilar(cfg, log)

    if "--simulador" in sys.argv:
        cfg.actualizar({"puerto": PUERTO_SIMULADOR})
    if not HAY_PYSERIAL and cfg["puerto"].upper() != PUERTO_SIMULADOR:
        log.warning("pyserial no está instalado: solo funcionará el simulador "
                    "(pip install pyserial)")

    servicio = Servicio(cfg)
    alpaca = ServidorAlpaca(servicio, cfg["web"]["puerto"]) if cfg["alpaca"]["activo"] else None
    parar = threading.Event()
    mqtt = ClienteMQTT(cfg, servicio)
    actualizaciones = Actualizaciones(cfg)
    web = ServidorWeb(servicio, alpaca, al_salir=parar.set, mqtt=mqtt, actualizaciones=actualizaciones)

    try:
        web.iniciar()
    except OSError as e:
        log.error("No se pudo abrir el panel web en el puerto %s: %s. "
                  "¿Está ya abierta otra copia del programa?", cfg["web"]["puerto"], e)
        return 1
    if alpaca:
        try:
            alpaca.iniciar()
        except OSError as e:
            log.error("No se pudo abrir el servidor Alpaca en el puerto %s: %s",
                      cfg["alpaca"]["puerto"], e)
            alpaca = None
    servicio.iniciar()
    mqtt.start()
    actualizaciones.start()

    log.info("Panel: %s", url)
    ip = ip_local()
    if ip and not cfg["web"]["solo_este_pc"]:
        log.info("Desde el móvil o la tablet (misma red): http://%s:%s/", ip, cfg["web"]["puerto"])
    if "--panel" in arg or (cfg["web"]["abrir_navegador"] and not arg & {"--sin-navegador", "--inicio"}):
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    log.info("Pulsa Ctrl+C para cerrar.")

    signal.signal(signal.SIGINT, lambda *_: parar.set())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_: parar.set())
    while not parar.is_set():
        time.sleep(0.5)

    log.info("Cerrando…")
    mqtt.parar()
    actualizaciones.parar()
    servicio.parar()
    if alpaca:
        alpaca.parar()
    web.parar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
