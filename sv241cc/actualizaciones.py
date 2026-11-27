"""Aviso de versión nueva: compara la compilación instalada con la última de GitHub Releases."""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.request

from ._compilacion import COMPILACION

log = logging.getLogger("sv241.actualizaciones")

REPO = "POP1PO/sv241-control-center"
ETIQUETA = "control-center-ultimo"
URL_API = f"https://api.github.com/repos/{REPO}/releases/tags/{ETIQUETA}"
URL_DESCARGA = f"https://github.com/{REPO}/releases/tag/{ETIQUETA}"


class Actualizaciones(threading.Thread):
    def __init__(self, cfg):
        super().__init__(name="sv241-actualizaciones", daemon=True)
        self.cfg = cfg
        self.estado = {"instalada": COMPILACION, "ultima": None, "hay_nueva": False,
                       "url": URL_DESCARGA, "comprobado": None, "error": None}
        self._parar = threading.Event()

    def comprobar(self) -> dict:
        try:
            req = urllib.request.Request(URL_API, headers={"Accept": "application/vnd.github+json",
                                                           "User-Agent": "SV241ControlCenter"})
            with urllib.request.urlopen(req, timeout=15) as r:
                datos = json.load(r)
            m = re.search(r"compilación (\d+)|build (\d+)", datos.get("name", ""), re.I)
            ultima = int(next(g for g in m.groups() if g)) if m else None
            self.estado.update(ultima=ultima, error=None, comprobado=time.time(),
                               hay_nueva=bool(ultima and COMPILACION and ultima > COMPILACION))
        except Exception as e:      # sin internet o repositorio privado: no es un error grave
            self.estado.update(error=str(e), comprobado=time.time())
            log.info("No se pudo comprobar si hay versión nueva: %s", e)
        return dict(self.estado)

    def parar(self) -> None:
        self._parar.set()

    def run(self) -> None:
        self._parar.wait(60)            # que arranque todo antes
        while not self._parar.is_set():
            if self.cfg["actualizaciones"]["comprobar"]:
                self.comprobar()
            self._parar.wait(6 * 3600)
