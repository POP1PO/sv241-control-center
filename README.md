<p align="center"><img src="recursos/logo.png" width="128" alt="SV241 Control Center"></p>

# SV241 Control Center

**Español** · [English](README.en.md)

Programa para Windows que controla la caja de alimentación **SVBONY SV241 Pro** desde un panel
web (en el PC, el móvil o la tablet) y desde **N.I.N.A.** como interruptor ASCOM Alpaca. Además
añade funciones de observatorio inspiradas en los ordenadores PrimaLuceLab EAGLE: horarios del Sol,
acciones automáticas al anochecer, GPS, detector de golpes, domótica por MQTT y más.

Autor: **Roberto Ferrando**

---

## Capturas

Capturas del programa funcionando en modo simulador (sin la caja conectada).

**Panel principal**: sensores, salidas, secuencias, regulables, calentador automático e historial.

<img src="docs/capturas/panel.png" alt="Panel principal de SV241 Control Center">

<table>
<tr>
<td width="72%"><b>Modo nocturno rojo</b>, para no perder la adaptación a la oscuridad.<br><img src="docs/capturas/panel-nocturno.png" alt="Panel en modo nocturno rojo"></td>
<td width="28%"><b>En el móvil</b><br><img src="docs/capturas/movil.png" alt="Panel en el móvil"></td>
</tr>
</table>

**Asistente de primer inicio**: elige el puerto COM; el CH340 del SV241 aparece marcado.

<img src="docs/capturas/asistente.png" alt="Asistente de primer inicio">

**Ajustes › Secuencias**: encendido y apagado en orden, con esperas entre pasos.

<img src="docs/capturas/ajustes-secuencias.png" alt="Ajustes de las secuencias de encendido y apagado">

**En N.I.N.A.** (Equipo › Interruptor): el SV241 aparece como «SV241 Pro», con las salidas con sus nombres y los sensores.

<img src="docs/capturas/nina-switch.png" alt="SV241 Pro conectado como interruptor en N.I.N.A.">

---

## Índice

1. [Para qué sirve](#para-qué-sirve)
2. [Qué necesitas](#qué-necesitas)
3. [Instalación](#instalación)
4. [Primeros pasos](#primeros-pasos)
5. [El panel](#el-panel)
6. [Usarlo con N.I.N.A.](#usarlo-con-nina)
7. [Secuencias de encendido y apagado](#secuencias-de-encendido-y-apagado)
8. [Arranque totalmente automático](#arranque-totalmente-automático)
9. [Observatorio: Sol, GPS y movimiento](#observatorio-sol-gps-y-movimiento)
10. [Módulo de sensores ESP32 (opcional)](#módulo-de-sensores-esp32-opcional)
11. [Domótica (MQTT y Home Assistant)](#domótica-mqtt-y-home-assistant)
12. [Vigilante y avisos de versión](#vigilante-y-avisos-de-versión)
13. [Archivos y datos](#archivos-y-datos)
14. [Problemas frecuentes](#problemas-frecuentes)
15. [Para desarrolladores](#para-desarrolladores)
16. [Seguridad](#seguridad)

---

## Para qué sirve

- **Controlar el SV241 Pro sin el programa oficial**: encender y apagar las salidas DC1–DC5 y los
  grupos USB, ajustar la salida regulable (0–15,3 V) y las bandas antirrocío PWM1 y PWM2.
- **Que N.I.N.A. lo vea como un interruptor** (Equipo › Interruptor), sin el driver de SVBONY:
  funciona por Alpaca en el mismo PC.
- **Tener el equipo encendido antes de que N.I.N.A. lo necesite**: arranca con Windows en segundo
  plano y enciende las salidas en orden (USB, montura, cámara…).
- **Calentador antirrocío automático**: mantiene la lente por encima del punto de rocío.
- **Automatizar la noche**: encender el equipo al acabar el crepúsculo, apagarlo al amanecer,
  activar el calentador, abrir N.I.N.A.…
- **Vigilar el telescopio**: inclinación del tubo y aviso si algo lo golpea (con el módulo opcional).
- **Integrarlo en tu domótica** (Home Assistant, Node-RED) por MQTT.
- **Guardar un registro** de tensión, temperaturas y humedad que se abre directamente en Excel.

Todo en **español** (por defecto) o **inglés**.

## Qué necesitas

### Imprescindible

| Qué | Detalles |
|-----|----------|
| SVBONY SV241 Pro | Conectado al PC por USB. Usa un chip CH340: Windows 10/11 suele instalar el driver solo. |
| PC con Windows 10 u 11 | De 64 bits. Vale un mini PC en el telescopio (por ejemplo, un Radxa X4 o un NUC). |
| Navegador | Edge, Chrome, Brave o Firefox, para ver el panel. |

**No hace falta instalar Python**: el `.exe` lo lleva todo dentro.

### Opcional

| Qué | Para qué |
|-----|----------|
| N.I.N.A. 3.x | Controlar las salidas desde tus secuencias de captura. |
| GPS USB (p. ej. VK-172 u-blox 7) | Posición y altitud del observatorio, hora exacta. |
| Módulo ESP32 + MPU6050 | Inclinómetro y detector de golpes. Ver [más abajo](#módulo-de-sensores-esp32-opcional). |
| Servidor MQTT | Domótica (Home Assistant trae uno: el complemento Mosquitto). |
| Internet | Solo para el mapa de ubicación y el aviso de versión nueva. Todo lo demás funciona sin conexión. |

## Instalación

1. Ve a **[Releases](../../releases)** y descarga `SV241ControlCenter.exe` (versión
   `control-center-ultimo`).
2. Haz **doble clic**. El programa:
   - se copia en `%LOCALAPPDATA%\Programs\SV241ControlCenter` (no necesita permisos de administrador),
   - crea el acceso «SV241 Control Center» en el menú Inicio,
   - se añade al arranque de Windows,
   - y se queda funcionando en segundo plano.
3. A partir de ahí arranca solo con Windows, **sin abrir ninguna ventana**. El panel se abre desde
   el menú Inicio.

> **Aviso de Windows SmartScreen**: como el `.exe` no está firmado digitalmente, la primera vez
> puede salir «Windows protegió su PC». Pulsa **Más información › Ejecutar de todas formas**.
> Algún antivirus también puede desconfiar de los programas creados con PyInstaller.

**Actualizar**: descarga el `.exe` nuevo y ábrelo igual. Sustituye al anterior y conserva tu
configuración.

**Desinstalar**: panel › Ajustes › Acerca de › **Desinstalar**. Quita el programa, el acceso del
menú Inicio y el arranque con Windows. La configuración y los registros se conservan en
`%APPDATA%\SV241ControlCenter` por si lo vuelves a instalar.

## Primeros pasos

Antes de empezar, **cierra el programa oficial de SVBONY y su driver ASCOM**: el puerto COM solo lo
puede usar un programa a la vez.

La primera vez se abre un **asistente** de tres pasos:

1. **Idioma y puerto COM** del SV241. «Automático» busca el chip CH340 en cada arranque. «Probar
   puerto elegido» comprueba que responde.
2. **Nombres de las salidas** (Montura, Cámara principal…). Se ven en el panel y en N.I.N.A.
3. **N.I.N.A. y panel**: encender en orden al arrancar, abrir N.I.N.A. automáticamente, activar el
   Switch Alpaca y permitir el acceso desde el móvil.

Todo se puede cambiar después en **Ajustes**. Si pasas el ratón por encima del símbolo **ⓘ** junto
a cada opción, aparece una explicación.

## El panel

Dirección: `http://localhost:8241` (desde el móvil o la tablet, `http://IP-del-PC:8241`).

- **Sensores**: tensión de entrada, potencia, temperatura ambiente, humedad, punto de rocío y
  temperatura de la lente.
- **Salidas**: encender y apagar cada una, o todas a la vez.
- **Regulables**: salida de 0–15,3 V y bandas PWM1/PWM2 en %.
- **Calentador automático**: ajusta la banda según el punto de rocío y el margen elegido.
- **Historial**: gráfica de temperaturas y punto de rocío (15 min o 1 h).
- **Secuencias**: botones de encender y apagar en orden.
- **Observatorio**: Sol y crepúsculos, GPS y mapa, inclinación y golpes.
- **Diagnóstico y sucesos**: estado de la conexión y todo lo que va pasando.
- **Modo nocturno**: todo en rojo para no perder la adaptación a la oscuridad.

## Usarlo con N.I.N.A.

1. En N.I.N.A.: **Equipo › Interruptor**, pulsa buscar y elige **«SV241 Pro»** (Alpaca).
2. Conecta. No necesita wifi: el servidor Alpaca está en el mismo PC, en el puerto **11112**.

Interruptores que ofrece:

| Id | Qué es | Valores |
|----|--------|---------|
| 0–4 | DC1–DC5 | encendido / apagado |
| 5 | USB-C + USB 1/2 | encendido / apagado |
| 6 | USB 3/4/5 | encendido / apagado |
| 7 | Salida regulable | 0–15,3 V |
| 8, 9 | PWM1, PWM2 | 0–100 % |
| 10 | Calentador automático | encendido / apagado |
| 11–15 | Tensión, temperatura ambiente, humedad, punto de rocío, temperatura de la lente | solo lectura |
| 16 | Secuencia de encendido | 1 la lanza; vale 1 mientras se ejecuta |
| 17 | Secuencia de apagado | 1 la lanza; vale 1 mientras se ejecuta |

El panel y N.I.N.A. funcionan a la vez. Los nombres que ve N.I.N.A. son los que pusiste en el
asistente (y en el idioma elegido, tras reiniciar el programa).

## Secuencias de encendido y apagado

La **secuencia de encendido** viene así de fábrica:

1. USB-C + USB 1/2 (enfocador y montura) y espera 2 s.
2. USB 3/4/5 (cámaras) y espera 5 s.
3. DC1, la montura, y espera 3 s.
4. DC2, la cámara principal.

Se puede ejecutar al arrancar el programa, cuando N.I.N.A. conecta el interruptor, con el botón
del panel, desde N.I.N.A. (interruptor 16) o con una acción automática al anochecer. La de
**apagado** hace lo contrario. Los pasos, el orden y las esperas se cambian en Ajustes › Secuencias.

## Arranque totalmente automático

1. Instala el `.exe` (queda en el arranque de Windows).
2. Ajustes › N.I.N.A. y panel: marca **«Abrir N.I.N.A. cuando el equipo esté encendido»** y
   comprueba la ruta de `NINA.exe` con **Comprobar**.
3. Opcional: el ID de tu perfil (N.I.N.A. › Opciones › General) y un archivo de secuencia avanzada
   que conecte el equipo, con «Iniciar esa secuencia automáticamente».

Al encender el PC: Windows → SV241 Control Center → USB, montura y cámara en orden → espera →
N.I.N.A. se abre con tu perfil y tu secuencia. **No pongas N.I.N.A. también en el arranque de
Windows**: ya lo abre este programa en el momento adecuado.

## Observatorio: Sol, GPS y movimiento

Configuración en Ajustes › **Observatorio**.

### Sol, crepúsculos y acciones automáticas

Con la ubicación del observatorio (escrita a mano o tomada del GPS) calcula para cada noche la
puesta de sol, el fin de los crepúsculos civil, náutico y astronómico, su inicio al amanecer y la
salida del sol.

Las **acciones automáticas** se ejecutan en uno de esos momentos, con minutos de margen antes o
después:

- secuencia de encendido o de apagado,
- activar o desactivar el calentador automático,
- abrir N.I.N.A.

Ejemplo: «fin del crepúsculo civil + 0 min → secuencia de encendido» y «inicio del crepúsculo civil
→ secuencia de apagado». Hay que marcar «Activar las acciones automáticas».

### GPS

Cualquier GPS que envíe frases NMEA por un puerto COM (por ejemplo el **VK-172**). El panel muestra
satélites, posición, altitud, un mapa de la ubicación y la diferencia con el reloj del PC.

- **Ajustar la hora de Windows** con el GPS: botón en el panel u opción automática. Windows solo lo
  permite si el programa se abre **como administrador**.
- **Si el VK-172 no aparece como puerto COM**: Windows Update le instala un «driver de sensor» de
  u-blox que oculta el puerto. En el Administrador de dispositivos, desinstala el dispositivo
  u-blox marcando «Intentar quitar el controlador», desenchufa, reinicia y vuelve a enchufar:
  aparecerá como «Dispositivo serie USB (COMx)». Tras una actualización grande de Windows puede
  volver a pasar.

### Inclinación y movimiento

Con el [módulo ESP32](#módulo-de-sensores-esp32-opcional):

- **Inclinación** del tubo respecto al horizonte (botón «Poner la inclinación a cero» para
  calibrar).
- **Detector de golpes**: avisa de sacudidas por viento, un cable que tira o un golpe, **sin
  confundirlas con el seguimiento ni con los GoTo** de la montura. Umbral ajustable (50 mg por
  defecto) y gráfica de los últimos 10 minutos.

> Para probarlo todo sin hardware, elige **«Simulador»** como puerto del GPS y del módulo.

## Módulo de sensores ESP32 (opcional)

Un módulo casero que, con un solo cable USB, da inclinación, golpes y (si quieres) GPS.

### Material

| Pieza | Notas |
|-------|-------|
| Placa ESP32 | El firmware trae los pines de la **Seeed XIAO ESP32-S3**; vale cualquier ESP32 cambiando los pines. |
| MPU6050 (placa GY-521) | Acelerómetro. |
| GPS NEO-6M o NEO-M8N | Opcional. Sus datos se reenvían por el mismo USB. |
| Cables y una caja | La caja debe ir **fija al tubo o a la montura**. |

### Conexiones (XIAO ESP32-S3)

| MPU6050 | ESP32 | | GPS | ESP32 |
|---------|-------|-|-----|-------|
| VCC | 3V3 | | VCC | 3V3 / 5V |
| GND | GND | | GND | GND |
| SDA | D4 (GPIO5) | | TX | D7 (GPIO44) |
| SCL | D5 (GPIO6) | | RX | D6 (GPIO43) |

### Cargar el firmware

1. Instala el [Arduino IDE](https://www.arduino.cc/en/software) y el soporte de placas **esp32**
   (de Espressif) desde el Gestor de placas.
2. Abre `firmware/modulo_sensores/modulo_sensores.ino`. No necesita librerías.
3. Elige tu placa y su puerto, y pulsa **Subir**.
4. En Ajustes › Observatorio, elige el puerto del módulo. Si lleva el GPS, elige ese mismo puerto
   también como puerto del GPS.

El módulo envía 25 veces por segundo una línea `{"ax":…,"ay":…,"az":…}` (aceleración en g) y
reenvía las frases NMEA del GPS.

## Domótica (MQTT y Home Assistant)

Ajustes › **Domótica**: servidor, puerto (1883), usuario y contraseña.

- Publica el estado cada pocos segundos en `sv241/estado` (JSON).
- Acepta órdenes:
  - `sv241/salida/N/set` con `ON` u `OFF` (N = 0–6),
  - `sv241/secuencia/set` con `encendido`, `apagado` o `cancelar`.
- Con **«Anunciar a Home Assistant»**, el SV241 aparece solo en Home Assistant con sus sensores
  (tensión, potencia, temperaturas, humedad, punto de rocío) y sus 7 interruptores.

El prefijo `sv241` se puede cambiar (útil si tienes más de una caja).

## Vigilante y avisos de versión

En Ajustes › Acerca de:

- **Vigilante**: si el programa se cierra por un error o deja de responder durante un minuto, se
  vuelve a abrir solo. Si lo cierras tú o lo desinstalas, no lo reabre.
- **Aviso de versión nueva**: cada 6 horas mira en GitHub si hay una compilación más nueva y lo
  avisa en el panel. Solo funciona si el repositorio es público.
- **Iniciar con Windows**, **Cerrar el programa** y **Desinstalar**.
- **Logo**: elige entre tres diseños (Energía y estrella, Luna y rayo, Observatorio); en modo nocturno se vuelve rojo.

## Archivos y datos

| Qué | Dónde |
|-----|-------|
| Programa | `%LOCALAPPDATA%\Programs\SV241ControlCenter\` |
| Configuración | `%APPDATA%\SV241ControlCenter\config.json` |
| Registros CSV (uno por día) | `%APPDATA%\SV241ControlCenter\registros\` |
| Log | `%APPDATA%\SV241ControlCenter\sv241.log` |

Puertos de red: panel **8241**, Alpaca **11112** (el 11111 queda libre para PwrBox5 Control
Center), búsqueda Alpaca por UDP **32227**.

## Problemas frecuentes

| Problema | Solución |
|----------|----------|
| No encuentra el SV241 | Cierra el programa de SVBONY, su driver en N.I.N.A. y cualquier terminal serie. Comprueba en el Administrador de dispositivos que aparece un «USB-SERIAL CH340 (COMx)». |
| N.I.N.A. no encuentra «SV241 Pro» | Comprueba que el programa está en marcha (abre el panel desde el menú Inicio) y que el Switch Alpaca está activado. Si el cortafuegos pregunta, permite el acceso. |
| El panel no abre desde el móvil | Desmarca «Panel solo para este PC», reinicia el programa y usa la IP del PC. |
| El GPS no tiene puerto COM | Ver la nota del VK-172 en [GPS](#gps). |
| No ajusta la hora | Abre el programa como administrador. |
| El mapa no se ve | Necesita internet. |
| SmartScreen o el antivirus bloquean el `.exe` | Ver el aviso en [Instalación](#instalación). |

## Para desarrolladores

Requisitos: Python 3.10+ y `pip install -r requirements.txt` (pyserial).

```
python sv241_control_center.py                 normal
python sv241_control_center.py --simulador     sin la caja (datos simulados)
python sv241_control_center.py --portable      guarda todo en la carpeta «datos»
python sv241_control_center.py --sin-navegador no abre el panel
```

El `.exe` lo compila GitHub Actions con PyInstaller en cada cambio y lo publica en Releases.

```
sv241_control_center.py    arranque, instalación y vigilante
sv241cc/protocolo.py       tramas y checksum del SV241
sv241cc/dispositivo.py     SV241 real (pyserial) y simulador
sv241cc/servicio.py        lectura, calentador, secuencias, automatización, registro
sv241cc/alpaca.py          Switch ASCOM Alpaca y discovery
sv241cc/web.py             panel web y API JSON
sv241cc/solar.py           posición del Sol y crepúsculos
sv241cc/sensores.py        GPS (NMEA), inclinómetro y detector de golpes
sv241cc/mqtt.py            cliente MQTT y Home Assistant
sv241cc/actualizaciones.py aviso de versión nueva
sv241cc/instalacion.py     autoinstalación, accesos directos, desinstalación
sv241cc/i18n.py            traducciones (español / inglés)
sv241cc/static/index.html  panel (asistente, panel y ajustes)
firmware/modulo_sensores/  firmware del módulo ESP32 + MPU6050
```

El protocolo del SV241 se dedujo del programa oficial de SVBONY y está **comprobado con un SV241
Pro real**. `sv241_prueba.py` queda como herramienta de diagnóstico.

## Seguridad

El panel, el servidor Alpaca y MQTT **no tienen contraseña propia**: úsalos solo en tu red de casa.
Si no necesitas el móvil, marca «Panel solo para este PC» y «Alpaca solo para este PC» en Ajustes.

---

SVBONY, N.I.N.A., PrimaLuceLab y EAGLE son marcas de sus respectivos dueños. Este proyecto no
está relacionado con ellos.
