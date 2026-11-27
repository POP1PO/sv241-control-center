"""Servicio central: mantiene abierto el puerto COM, lee la caja de forma
periodica, controla el calentador por punto de rocio y guarda el registro.

Todo lo demas (panel web y Switch Alpaca) habla con el SV241 a traves de
este servicio, nunca directamente con el puerto. Asi el COM solo lo usa
un programa y N.I.N.A. no tiene que abrirlo.
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import logging
import math
import threading
import time

from . import dispositivo as D
from . import nina
from . import protocolo as P
from . import solar
from .sensores import Sensores
from .config import Config, NOMBRES_CANALES, carpeta_datos
from .i18n import _

log = logging.getLogger("sv241")

NOMBRES_SUCESOS = {
    "puesta_sol": "Puesta de sol", "fin_civil": "Fin del crepúsculo civil",
    "fin_nautico": "Fin del crepúsculo náutico", "fin_astronomico": "Fin del crepúsculo astronómico",
    "inicio_astronomico": "Inicio del crepúsculo astronómico", "inicio_nautico": "Inicio del crepúsculo náutico",
    "inicio_civil": "Inicio del crepúsculo civil", "salida_sol": "Salida del sol",
}
NOMBRES_ACCIONES = {
    "encendido": "secuencia de encendido", "apagado": "secuencia de apagado",
    "calentador_on": "activar el calentador automático", "calentador_off": "desactivar el calentador automático",
    "nina": "abrir N.I.N.A.",
}

A_MAGNUS, B_MAGNUS = 17.62, 243.12   # constantes de Magnus (agua, -45..60 °C)


def punto_rocio(temp_c: float, humedad: float) -> float | None:
    if temp_c is None or humedad is None or humedad <= 0:
        return None
    g = math.log(min(humedad, 100) / 100) + A_MAGNUS * temp_c / (B_MAGNUS + temp_c)
    return B_MAGNUS * g / (A_MAGNUS - g)


class SinPermiso(Exception):
    pass


class Servicio:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.dev = None
        self._lock = threading.RLock()
        self._parar = threading.Event()
        self._despertar = threading.Event()
        self._hilo: threading.Thread | None = None
        self.estado_conexion = "desconectado"
        self.mensaje = _("Sin iniciar")
        self.ultimo: dict = {}
        self.historial = collections.deque(maxlen=1800)
        self.eventos = collections.deque(maxlen=200)
        self._integral = 0.0
        self._ultimo_registro = 0.0
        self.secuencia: dict | None = None        # secuencia en marcha (para el panel)
        self._cancelar_secuencia = threading.Event()
        self._secuencia_inicio_hecha = False
        self._inicio_listo = threading.Event()   # equipo encendido tras arrancar (o no habia nada que hacer)
        self.sensores = Sensores(cfg, self.evento)
        self._auto_hechas: set[str] = set()
        self._auto_ultima = time.time()
        self._noche_cache: tuple[float, tuple, dict] | None = None
        self.carpeta_registros = carpeta_datos() / "registros"
        self.carpeta_registros.mkdir(exist_ok=True)

    # ------------------------------------------------------------ eventos
    def evento(self, texto: str, nivel: str = "info") -> None:
        self.eventos.append({"t": time.time(), "nivel": nivel, "texto": texto})
        {"aviso": log.warning, "error": log.error}.get(nivel, log.info)(texto)

    # ------------------------------------------------------------ ciclo
    def iniciar(self) -> None:
        self._hilo = threading.Thread(target=self._bucle, name="sv241-servicio", daemon=True)
        self._hilo.start()
        self.sensores.aplicar()
        threading.Thread(target=self._bucle_automatico, name="sv241-sol", daemon=True).start()
        if self.cfg["nina"]["abrir_al_iniciar"]:
            threading.Thread(target=self._abrir_nina_tras_inicio, name="abrir-nina", daemon=True).start()

    def _abrir_nina_tras_inicio(self) -> None:
        c = self.cfg["nina"]
        if not self._inicio_listo.wait(c["espera_max_s"]):
            self.evento(_("El equipo no estuvo listo a tiempo: se abre N.I.N.A. igualmente"), "aviso")
        elif c["espera_s"] > 0:
            self.evento(_("Equipo encendido: N.I.N.A. se abrirá en {s} s", s=f"{c['espera_s']:g}"))
            if self._parar.wait(c["espera_s"]):
                return
        self.abrir_nina()

    def abrir_nina(self) -> str:
        try:
            texto = nina.abrir(self.cfg["nina"])
            self.evento(texto)
            return texto
        except Exception as e:
            self.evento(_("No se pudo abrir N.I.N.A.: {e}", e=e), "error")
            raise

    def parar(self) -> None:
        self._parar.set()
        self._despertar.set()
        self.sensores.parar()
        if self._hilo:
            self._hilo.join(timeout=5)
        self._cerrar()

    def reconectar(self) -> None:
        """Cierra y vuelve a abrir con la configuracion actual."""
        with self._lock:
            self._cerrar()
            self.estado_conexion = "desconectado"
        self._despertar.set()

    def _cerrar(self) -> None:
        with self._lock:
            if self.dev is not None:
                self.dev.desconectar()
                self.evento(_("Puerto cerrado ({p})", p=self.dev.puerto))
            self.dev = None

    def _resolver_puerto(self) -> str | None:
        puerto = self.cfg["puerto"]
        if puerto.lower() == "auto":
            return D.buscar_ch340()
        return puerto

    def _intentar_conectar(self) -> None:
        puerto = self._resolver_puerto()
        if not puerto:
            self.estado_conexion = "error"
            self.mensaje = _("No se encuentra ningún puerto CH340. Elige el puerto en Ajustes.")
            return
        self.estado_conexion = "conectando"
        self.mensaje = _("Conectando a {p}…", p=puerto)
        dev = D.crear(puerto, self.cfg["baudios"])
        try:
            dev.conectar()
        except Exception as e:
            self.estado_conexion = "error"
            self.mensaje = str(e)
            self.evento(str(e), "error")
            return
        with self._lock:
            self.dev = dev
            self.estado_conexion = "conectado"
            self.mensaje = _("Conectado: {d}", d=dev.descripcion)
        self.evento(self.mensaje)
        if not self._secuencia_inicio_hecha:
            self._secuencia_inicio_hecha = True   # solo una vez por arranque del programa
            if self.cfg["secuencias"]["encendido"]["al_iniciar"]:
                try:
                    self.iniciar_secuencia("encendido", marcar_inicio=True)
                except Exception as e:
                    self.evento(_("Secuencia de encendido al iniciar: {e}", e=e), "aviso")
                    self._inicio_listo.set()
            else:
                self._inicio_listo.set()

    def _bucle(self) -> None:
        while not self._parar.is_set():
            if self.dev is None or not self.dev.conectado:
                if self.dev is not None:
                    self.evento(_("Se perdió la conexión con el SV241"), "error")
                    self._cerrar()
                self._intentar_conectar()
                espera = 1 if self.dev else 5
            else:
                try:
                    self._leer_todo()
                except Exception as e:
                    self.evento(_("Error de lectura: {e}", e=e), "aviso")
                espera = max(1, self.cfg["intervalo_s"])
            self._despertar.wait(espera)
            self._despertar.clear()

    # ------------------------------------------------------------ lectura
    def _leer_todo(self) -> None:
        dev = self.dev
        est = dev.leer_estado()
        sens = {}
        for cmd, nombre in P.SENSORES.items():
            try:
                sens[nombre] = dev.leer_sensor(cmd)
            except (P.ErrorProtocolo, D.ErrorDispositivo) as e:
                sens[nombre] = None
                log.debug("sensor %s: %s", nombre, e)
        dp = punto_rocio(sens.get("temp_ambiente"), sens.get("humedad"))
        sens["punto_rocio"] = round(dp, 2) if dp is not None else None
        tl = sens.get("temp_lente")
        sens["margen_lente"] = round(tl - dp, 2) if tl is not None and dp is not None else None

        calent = self._calentador(est, sens)
        if calent.get("enviar") is not None:
            canal, bruto = calent.pop("enviar")
            try:
                dev.fijar_canal(canal, bruto)
                if canal == P.CANAL_PWM1:
                    est.pwm1 = bruto
                else:
                    est.pwm2 = bruto
            except Exception as e:
                self.evento(_("Calentador: no se pudo ajustar ({e})", e=e), "aviso")

        ahora = time.time()
        snap = {
            "t": ahora,
            "salidas": est.salidas,
            "regulable_bruto": est.regulable,
            "regulable_v": round(P.bruto_a_voltios(est.regulable), 2),
            "pwm1_pct": round(P.pwm_a_pct(est.pwm1)),
            "pwm2_pct": round(P.pwm_a_pct(est.pwm2)),
            "sensores": sens,
            "calentador": calent,
        }
        with self._lock:
            self.ultimo = snap
            self.historial.append({"t": ahora, "ta": sens.get("temp_ambiente"),
                                   "tl": tl, "pr": sens["punto_rocio"],
                                   "h": sens.get("humedad"), "v": sens.get("tension")})
        self._registrar(snap)

    # ------------------------------------------------------------ calentador
    def _calentador(self, est: P.Estado, sens: dict) -> dict:
        c = self.cfg["calentador"]
        canal = c["canal"] if c["canal"] in (P.CANAL_PWM1, P.CANAL_PWM2) else P.CANAL_PWM1
        actual = est.pwm1 if canal == P.CANAL_PWM1 else est.pwm2
        info = {"auto": c["auto"], "canal": canal, "pct": round(P.pwm_a_pct(actual)),
                "objetivo": None, "estado": _("manual")}
        if not c["auto"]:
            self._integral = 0.0
            return info
        dp = sens.get("punto_rocio")
        ref = sens.get("temp_lente")
        if ref is None:
            ref = sens.get("temp_ambiente")
        if dp is None or ref is None:
            info["estado"] = _("sin datos de sensores")
            return info
        objetivo = dp + c["margen_c"]
        falta = objetivo - ref
        # Proporcional + integral lenta: suficiente para algo tan lento como la temperatura
        self._integral += falta * c["ganancia_pct_c"] * 0.05
        self._integral = max(c["min_pct"], min(c["max_pct"], self._integral))
        pct = max(c["min_pct"], min(c["max_pct"], falta * c["ganancia_pct_c"] + self._integral))
        info.update(objetivo=round(objetivo, 2), pct=round(pct), estado=_("automático"))
        bruto = P.pct_a_pwm(pct)
        if bruto != actual:
            if self.escritura_permitida():
                info["enviar"] = (canal, bruto)
            else:
                info["estado"] = _("automático (solo cálculo: escritura bloqueada)")
        return info

    # ------------------------------------------------------------ escritura
    def escritura_permitida(self) -> bool:
        dev = self.dev
        return dev is not None  # protocolo comprobado con un SV241 Pro real

    def _escribir(self, canal: int, valor: int, texto: str) -> None:
        dev = self.dev
        if dev is None or not dev.conectado:
            raise D.ErrorDispositivo(_("El SV241 no está conectado"))
        if not self.escritura_permitida():
            raise SinPermiso(_("Escritura bloqueada: el protocolo de órdenes aún no está confirmado. "
                               "Actívala en Ajustes cuando lo confirmes."))
        dev.fijar_canal(canal, valor)
        self.evento(texto)
        self._despertar.set()   # relee enseguida para reflejar el cambio

    def nombre_canal(self, canal: int) -> str:
        n = self.cfg["canales"][canal]["nombre"]
        return f"{_(NOMBRES_CANALES[canal])} ({_(n) if n == 'Libre' else n})"

    def fijar_salida(self, canal: int, encendida: bool) -> None:
        if not 0 <= canal < P.N_INTERRUPTORES:
            raise ValueError(_("Canal fuera de rango"))
        self._escribir(canal, 1 if encendida else 0,
                       _("{canal}: {estado}", canal=self.nombre_canal(canal), estado=_("encendida" if encendida else "apagada")))
        if self.ultimo:
            self.ultimo["salidas"][canal] = encendida

    def fijar_regulable(self, voltios: float) -> None:
        self._escribir(P.CANAL_REGULABLE, P.voltios_a_bruto(voltios),
                       f"{self.nombre_canal(P.CANAL_REGULABLE)}: {voltios:.1f} V")

    def fijar_pwm(self, canal: int, pct: float) -> None:
        if canal not in (P.CANAL_PWM1, P.CANAL_PWM2):
            raise ValueError(_("Canal PWM no valido"))
        c = self.cfg["calentador"]
        if c["auto"] and c["canal"] == canal:
            self.cfg.actualizar({"calentador": {"auto": False}})
            self.evento(_("Calentador automático desactivado por ajuste manual"))
        self._escribir(canal, P.pct_a_pwm(pct), f"{self.nombre_canal(canal)}: {pct:.0f} %")

    def fijar_calentador_auto(self, activo: bool) -> None:
        self.cfg.actualizar({"calentador": {"auto": bool(activo)}})
        self._integral = 0.0
        self.evento(_("Calentador automático {estado}", estado=_("activado" if activo else "desactivado")))
        self._despertar.set()

    # ------------------------------------------------------------ Sol y automatización
    def noche(self) -> dict | None:
        """Crepúsculos de la noche en curso (se recalcula cada 10 minutos)."""
        ub = self.sensores.ubicacion()
        if ub is None:
            return None
        clave = (round(ub[0], 2), round(ub[1], 2))
        if self._noche_cache and self._noche_cache[1] == clave and time.time() - self._noche_cache[0] < 600:
            return self._noche_cache[2]
        n = solar.noche(ub[0], ub[1])
        n["lat"], n["lon"] = ub[0], ub[1]
        n["fuente"] = "gps" if self.cfg["ubicacion"]["desde_gps"] and self.sensores.gps.datos()["fijo"] else "manual"
        self._noche_cache = (time.time(), clave, n)
        return n

    def proximas_acciones(self) -> list[dict]:
        n = self.noche()
        if not n:
            return []
        res = []
        for r in self.cfg["automatizacion"]["reglas"]:
            ts = n["sucesos"].get(r["suceso"])
            if ts:
                res.append({**r, "t": ts + r["desfase_min"] * 60})
        return sorted(res, key=lambda x: x["t"])

    def _bucle_automatico(self) -> None:
        while not self._parar.wait(20):
            try:
                ahora = time.time()
                if self.cfg["automatizacion"]["activo"]:
                    for a in self.proximas_acciones():
                        clave = f"{a['suceso']}|{a['accion']}|{int(a['t'] // 60)}"
                        if self._auto_ultima < a["t"] <= ahora and clave not in self._auto_hechas:
                            self._auto_hechas.add(clave)
                            self._accion_automatica(a)
                self._auto_ultima = ahora
                if len(self._auto_hechas) > 200:
                    self._auto_hechas.clear()
            except Exception as e:
                log.warning("automatización: %s", e)

    def _accion_automatica(self, a: dict) -> None:
        self.evento(_("Automático ({s}): {a}", s=_(NOMBRES_SUCESOS[a["suceso"]]), a=_(NOMBRES_ACCIONES[a["accion"]])))
        try:
            if a["accion"] in ("encendido", "apagado"):
                self.iniciar_secuencia(a["accion"])
            elif a["accion"] == "calentador_on":
                self.fijar_calentador_auto(True)
            elif a["accion"] == "calentador_off":
                self.fijar_calentador_auto(False)
            elif a["accion"] == "nina":
                self.abrir_nina()
        except Exception as e:
            self.evento(_("La acción automática falló: {e}", e=e), "error")

    # ------------------------------------------------------------ secuencias
    def _aplicar_paso(self, canal: int, valor: float) -> None:
        if canal < P.N_INTERRUPTORES:
            self.fijar_salida(canal, valor >= 0.5)
        elif canal == P.CANAL_REGULABLE:
            self.fijar_regulable(max(0.0, min(P.REGULABLE_MAX_V, valor)))
        else:
            self.fijar_pwm(canal, max(0.0, min(100.0, valor)))

    def iniciar_secuencia(self, nombre: str, marcar_inicio: bool = False) -> None:
        if nombre not in ("encendido", "apagado"):
            raise ValueError(_("Secuencia desconocida"))
        if self.secuencia is not None:
            raise ValueError(_("Ya hay una secuencia en marcha ({n})", n=_(self.secuencia['nombre'])))
        if self.dev is None or not self.dev.conectado:
            raise D.ErrorDispositivo(_("El SV241 no está conectado"))
        if not self.escritura_permitida():
            raise SinPermiso(_("Escritura bloqueada: el protocolo de órdenes aún no está confirmado."))
        pasos = list(self.cfg["secuencias"][nombre]["pasos"])
        if not pasos:
            raise ValueError(_("La secuencia de {n} no tiene pasos (Ajustes › Secuencias)", n=_(nombre)))
        self._cancelar_secuencia.clear()
        self.secuencia = {"nombre": nombre, "paso": 0, "total": len(pasos), "texto": _("Empezando…")}
        threading.Thread(target=self._ejecutar_secuencia, args=(nombre, pasos, marcar_inicio),
                         name=f"secuencia-{nombre}", daemon=True).start()

    def cancelar_secuencia(self) -> None:
        self._cancelar_secuencia.set()

    def _ejecutar_secuencia(self, nombre: str, pasos: list[dict], marcar_inicio: bool = False) -> None:
        self.evento(_("Secuencia de {n}: inicio ({k} pasos)", n=_(nombre), k=len(pasos)))
        try:
            for n, paso in enumerate(pasos, 1):
                if self._cancelar_secuencia.is_set():
                    self.evento(_("Secuencia de {n}: cancelada", n=_(nombre)), "aviso")
                    return
                canal = paso["canal"]
                self.secuencia.update(paso=n, texto=_("Paso {n}/{t}: {c}", n=n, t=len(pasos), c=self.nombre_canal(canal)))
                try:
                    self._aplicar_paso(canal, paso["valor"])
                except Exception as e:
                    self.evento(_("Secuencia de {n}: paso {k} falló ({e}); se detiene", n=_(nombre), k=n, e=e), "error")
                    return
                espera = paso["espera_s"]
                if espera and n < len(pasos):
                    self.secuencia["texto"] = _("Paso {n}/{t} hecho · esperando {s} s", n=n, t=len(pasos), s=f"{espera:g}")
                    if self._cancelar_secuencia.wait(espera):
                        self.evento(_("Secuencia de {n}: cancelada", n=_(nombre)), "aviso")
                        return
            self.evento(_("Secuencia de {n}: terminada", n=_(nombre)))
        finally:
            self.secuencia = None
            self._despertar.set()
            if marcar_inicio:
                self._inicio_listo.set()

    # ------------------------------------------------------------ prueba de puerto
    def probar_puerto(self, puerto: str) -> dict:
        """Abre un puerto un momento para ver si contesta como un SV241."""
        with self._lock:
            if self.dev is not None and self.dev.puerto.upper() == puerto.upper() and self.dev.conectado:
                return {"ok": True, "mensaje": _("{p} ya está en uso por la aplicación y responde.", p=puerto)}
        dev = D.crear(puerto, self.cfg["baudios"])
        try:
            dev.conectar()
            e = dev.leer_estado()
            return {"ok": True, "mensaje": _("{p} responde como un SV241 ({n} de 7 salidas encendidas).",
                                              p=puerto, n=sum(e.salidas))}
        except Exception as ex:
            return {"ok": False, "mensaje": str(ex)}
        finally:
            dev.desconectar()

    # ------------------------------------------------------------ estado para el panel
    def instantanea(self) -> dict:
        with self._lock:
            dev = self.dev
            return {
                "estado_conexion": self.estado_conexion,
                "mensaje": self.mensaje,
                "puerto": dev.puerto if dev else None,
                "descripcion": dev.descripcion if dev else None,
                "simulado": bool(dev and dev.simulado),
                "escritura_permitida": self.escritura_permitida(),
                "datos": self.ultimo if dev else {},
                "secuencia": dict(self.secuencia) if self.secuencia else None,
            }

    # ------------------------------------------------------------ registro CSV
    def _registrar(self, snap: dict) -> None:
        r = self.cfg["registro"]
        if not r["activo"] or snap["t"] - self._ultimo_registro < r["intervalo_s"]:
            return
        self._ultimo_registro = snap["t"]
        fecha = dt.datetime.fromtimestamp(snap["t"])
        ruta = self.carpeta_registros / f"sv241_{fecha:%Y-%m-%d}.csv"
        nuevo = not ruta.exists()
        s = snap["sensores"]

        def num(x):  # coma decimal para que Excel en castellano lo abra bien
            return "" if x is None else f"{x:.2f}".replace(".", ",")
        try:
            with ruta.open("a", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                if nuevo:
                    w.writerow(["fecha", "hora", "tension_V", "temp_ambiente_C", "humedad_pct",
                                "punto_rocio_C", "temp_lente_C", "potencia_bruto",
                                "pwm1_pct", "pwm2_pct", "regulable_V"] + NOMBRES_CANALES[:7])
                w.writerow([f"{fecha:%Y-%m-%d}", f"{fecha:%H:%M:%S}", num(s.get("tension")),
                            num(s.get("temp_ambiente")), num(s.get("humedad")), num(s.get("punto_rocio")),
                            num(s.get("temp_lente")), num(s.get("potencia")),
                            snap["pwm1_pct"], snap["pwm2_pct"], num(snap["regulable_v"])]
                           + [int(x) for x in snap["salidas"]])
        except OSError as e:
            self.evento(_("No se pudo escribir el registro: {e}", e=e), "aviso")
        if fecha.hour == 12 and fecha.minute == 0:
            self._limpiar_registros()

    def _limpiar_registros(self) -> None:
        limite = time.time() - self.cfg["registro"]["dias_guardar"] * 86400
        for f in self.carpeta_registros.glob("sv241_*.csv"):
            try:
                if f.stat().st_mtime < limite:
                    f.unlink()
            except OSError:
                pass
