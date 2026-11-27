"""Abrir N.I.N.A. automaticamente cuando el equipo ya tiene corriente.

N.I.N.A. 3.x acepta estas opciones de linea de comandos:
  --profileid <id>       carga ese perfil al arrancar
  --sequencefile <ruta>  carga un archivo de secuencia
  --runsequence          inicia la secuencia cargada (y pasa a la pestaña de captura)
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from .i18n import _

RUTA_POR_DEFECTO = r"C:\Program Files\N.I.N.A. - Nighttime Imaging 'N' Astronomy\NINA.exe"


def nina_en_marcha() -> bool:
    """True si ya hay un NINA.exe abierto (solo Windows)."""
    if sys.platform != "win32":
        return False
    try:
        salida = subprocess.run(["tasklist", "/FI", "IMAGENAME eq NINA.exe", "/NH"],
                                capture_output=True, text=True, timeout=10,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return "nina.exe" in salida.lower()
    except (OSError, subprocess.SubprocessError):
        return False


def comprobar(cfg_nina: dict) -> dict:
    ruta = Path(cfg_nina.get("ruta") or RUTA_POR_DEFECTO)
    errores = []
    if not ruta.is_file():
        errores.append(_("No se encuentra N.I.N.A. en: {r}", r=ruta))
    sec = cfg_nina.get("secuencia", "").strip()
    if sec and not Path(sec).is_file():
        errores.append(_("No se encuentra el archivo de secuencia: {s}", s=sec))
    return {"ok": not errores, "mensaje": " · ".join(errores) or _("N.I.N.A. encontrado"),
            "en_marcha": nina_en_marcha()}


def abrir(cfg_nina: dict) -> str:
    """Abre N.I.N.A. con las opciones configuradas. Devuelve un texto para el registro."""
    if nina_en_marcha():
        return _("N.I.N.A. ya estaba abierto: no se abre otra vez")
    ruta = Path(cfg_nina.get("ruta") or RUTA_POR_DEFECTO)
    if not ruta.is_file():
        raise FileNotFoundError(_("No se encuentra N.I.N.A. en {r}", r=ruta))
    args = [str(ruta)]
    perfil = cfg_nina.get("perfil_id", "").strip()
    if perfil:
        args += ["--profileid", perfil]
    sec = cfg_nina.get("secuencia", "").strip()
    if sec:
        args += ["--sequencefile", sec]
        if cfg_nina.get("ejecutar_secuencia"):
            args += ["--runsequence"]
    subprocess.Popen(args, cwd=str(ruta.parent), close_fds=True,
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) if os.name == "nt" else 0)
    return _("N.I.N.A. abierto con la secuencia {s}", s=Path(sec).name) if sec else _("N.I.N.A. abierto")
