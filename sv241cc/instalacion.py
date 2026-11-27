"""Instalación en Windows del .exe: carpeta propia, arranque con Windows,
acceso en el menú Inicio y desinstalación.

Primer doble clic al .exe descargado -> se copia a
%LOCALAPPDATA%\\Programs\\SV241ControlCenter, crea los accesos y se queda en
marcha en segundo plano (sin navegador). La configuración y los registros
siguen en %APPDATA%\\SV241ControlCenter, así que se conservan al actualizar.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

from .i18n import _

APP = "SV241 Control Center"
EXE = "SV241ControlCenter.exe"
FROZEN = getattr(sys, "frozen", False)
CARPETA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Programs", "SV241ControlCenter")
EXE_INSTALADO = os.path.join(CARPETA, EXE)
_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _menu(*partes: str) -> str:
    return os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs", *partes)


def acceso_inicio() -> str:
    return _menu("Startup", f"{APP}.lnk")


def acceso_menu() -> str:
    return _menu(f"{APP}.lnk")


def es_windows() -> bool:
    return os.name == "nt"


def instalado_aqui() -> bool:
    try:
        return FROZEN and os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(EXE_INSTALADO)
    except Exception:
        return False


def _programa() -> tuple[str, str]:
    """Ejecutable y argumentos base de este programa (exe o Python)."""
    if FROZEN:
        return sys.executable, ""
    py = sys.executable
    pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
    script = os.path.abspath(sys.argv[0])
    return (pyw if os.path.exists(pyw) else py), f'"{script}"'


def crear_acceso(lnk: str, destino: str, args: str, descripcion: str = APP) -> None:
    q = lambda x: x.replace("'", "''")
    os.makedirs(os.path.dirname(lnk), exist_ok=True)
    carpeta = os.path.dirname(destino) if FROZEN else os.path.dirname(os.path.abspath(sys.argv[0]))
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{q(lnk)}');"
          f"$s.TargetPath='{q(destino)}';$s.Arguments='{q(args)}';"
          f"$s.WorkingDirectory='{q(carpeta)}';$s.Description='{q(descripcion)}';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                   check=True, capture_output=True, creationflags=_SIN_VENTANA)


def inicio_activado() -> bool:
    return es_windows() and os.path.exists(acceso_inicio())


def poner_inicio(activar: bool) -> None:
    if not es_windows():
        raise ValueError(_("el arranque automático solo se puede configurar en Windows"))
    lnk = acceso_inicio()
    if not activar:
        if os.path.exists(lnk):
            os.remove(lnk)
        return
    destino, base = _programa()
    crear_acceso(lnk, destino, (base + " --inicio").strip())


def otra_copia(puerto_web: int) -> bool:
    """True si ya hay un SV241 Control Center respondiendo en ese puerto."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto_web}/api/config", timeout=1.5) as r:
            return "SV241" in r.read().decode("utf-8", "replace")
    except Exception:
        return False


def _cerrar_otra(puerto_web: int) -> None:
    try:
        urllib.request.urlopen(urllib.request.Request(
            f"http://127.0.0.1:{puerto_web}/api/salir", data=b"{}", method="POST",
            headers={"Content-Type": "application/json"}), timeout=3).read()
    except Exception:
        pass
    for _i in range(20):
        time.sleep(0.5)
        if not otra_copia(puerto_web):
            break
    time.sleep(1.0)


def instalar(puerto_web: int) -> None:
    """Copia el .exe a su carpeta, crea los accesos y lo deja en marcha."""
    if otra_copia(puerto_web):          # versión anterior en marcha: se sustituye
        _cerrar_otra(puerto_web)
    os.makedirs(CARPETA, exist_ok=True)
    for _i in range(10):
        try:
            shutil.copy2(sys.executable, EXE_INSTALADO)
            break
        except PermissionError:
            time.sleep(1.0)
    else:
        raise IOError(_("no se puede sustituir el programa instalado (¿sigue abierto?)"))
    crear_acceso(acceso_inicio(), EXE_INSTALADO, "--inicio")
    crear_acceso(acceso_menu(), EXE_INSTALADO, "--panel", _("Abre el panel del SV241"))
    subprocess.Popen([EXE_INSTALADO, "--inicio"], cwd=CARPETA, close_fds=True,
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                     | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))


def desinstalar() -> None:
    """Quita los accesos y borra la carpeta del programa al cerrarse.
    La configuración (%APPDATA%\\SV241ControlCenter) se conserva."""
    for lnk in (acceso_inicio(), acceso_menu()):
        try:
            if os.path.exists(lnk):
                os.remove(lnk)
        except OSError:
            pass
    if instalado_aqui():
        subprocess.Popen(f'cmd /c ping -n 7 127.0.0.1 >nul & rmdir /s /q "{CARPETA}"', shell=True,
                         close_fds=True, creationflags=_SIN_VENTANA | getattr(subprocess, "DETACHED_PROCESS", 0))


def mensaje(texto: str, error: bool = False) -> None:
    """Ventana de aviso de Windows (el .exe no tiene consola)."""
    print(texto)
    if es_windows():
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, texto, APP, 0x10 if error else 0x40)
        except Exception:
            pass
