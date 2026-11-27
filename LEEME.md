# SV241 Control Center

Aplicación propia para controlar la caja de alimentación SVBONY SV241 Pro desde un panel web
(PC, móvil o tablet) y desde N.I.N.A. mediante un Switch ASCOM Alpaca.

Autor: Roberto Ferrando

## Qué hace

- **Servicio**: es el único programa que abre el puerto COM del SV241. Lo mantiene abierto, lee
  la caja cada pocos segundos y, si se pierde la conexión, vuelve a conectar solo.
- **Panel web** en `http://localhost:8241`: sensores, salidas, regulables, calentador automático,
  historial, sucesos y modo nocturno rojo. Se puede abrir desde el móvil o la tablet si están en
  la misma red.
- **Switch Alpaca** en el puerto 11112 para N.I.N.A. (el 11111 lo usa PwrBox5 Control Center), con búsqueda automática (discovery). No
  necesita wifi: funciona en el mismo PC.
- **Calentador automático por punto de rocío**: controla PWM1 (o PWM2) para mantener la lente por
  encima del punto de rocío más un margen.
- **Registro CSV**: un archivo por día, en formato que Excel en castellano abre directamente.
- **Simulador**: para probarlo todo sin tener la caja.

## Instalación fácil (Windows): SV241ControlCenter.exe

1. Descarga `SV241ControlCenter.exe` de la sección **Releases** del repositorio
   (versión `control-center-ultimo`).
2. Haz doble clic. Se instala solo en `%LOCALAPPDATA%\Programs\SV241ControlCenter`, crea el
   acceso «SV241 Control Center» en el menú Inicio, lo pone en el arranque de Windows y abre el
   panel. No necesita Python ni permisos de administrador.
3. A partir de ahí arranca con Windows **en segundo plano, sin abrir el navegador**: cuando abras
   N.I.N.A., el Switch «SV241 Pro» ya está disponible. El panel se abre desde el menú Inicio.

En **Ajustes › Acerca de › Programa**: «Iniciar con Windows», «Cerrar el programa» y «Desinstalar»
(quita los accesos y el programa; la configuración y los registros se conservan en
`%APPDATA%\SV241ControlCenter`).

## Idioma / Language

Español por defecto. En el paso 1 del asistente o en Ajustes › Conexión, «Idioma / Language» →
English: cambia el panel, los sucesos y los nombres que ve N.I.N.A. (estos al reiniciar el programa).

## Instalación con Python (para desarrollo)

1. Instala Python 3.10 o superior desde python.org (marca «Add Python to PATH»).
2. En una consola, dentro de esta carpeta: `pip install -r requirements.txt`
3. Ejecuta `iniciar.bat`, o bien `python sv241_control_center.py`.

Sin la caja: `iniciar_simulador.bat`, o bien `python sv241_control_center.py --simulador`.

La primera vez se abre un **asistente** con tres pasos: puerto COM, nombres de las salidas, y
N.I.N.A. y panel. Después todo se puede cambiar en **Ajustes**.

Con Python, el arranque con Windows se pone con `crear_acceso_inicio.bat` y se quita con
`quitar_acceso_inicio.bat` (con el .exe no hacen falta).

## Arranque totalmente automático

1. Instala el .exe (o, con Python, ejecuta `crear_acceso_inicio.bat` una vez).
2. En Ajustes › N.I.N.A. y panel, marca «Abrir N.I.N.A. cuando el equipo esté encendido» y
   comprueba la ruta de NINA.exe con el botón «Comprobar».
3. Opcional: indica el ID de tu perfil (N.I.N.A. › Opciones › General) y un archivo de secuencia
   avanzada que conecte el equipo, con «Iniciar esa secuencia automáticamente» marcado.

Al encender el PC: Windows → SV241 Control Center → USB, montura y cámara en orden → espera →
N.I.N.A. se abre (con tu perfil y la secuencia, si los indicaste).

No pongas también N.I.N.A. en el Inicio de Windows: lo abre este programa en el momento adecuado.

Las opciones de N.I.N.A. que se usan son --profileid, --sequencefile y --runsequence (N.I.N.A. 3.x).
La secuencia que conecta el equipo se crea dentro de N.I.N.A.; algunos usuarios usan para ello el
plugin «Connector».

## Observatorio (ideas tomadas del PrimaLuceLab EAGLE)

Panel › tarjeta **Observatorio** y Ajustes › **Observatorio** / **Domótica**:

- **Sol y crepúsculos**: con tu ubicación (escrita a mano o del GPS) calcula la puesta de sol y
  los crepúsculos civil, náutico y astronómico de la noche.
- **Acciones automáticas**: «al acabar el crepúsculo civil → secuencia de encendido», «al salir
  el sol → secuencia de apagado», activar el calentador, abrir N.I.N.A.… con minutos de desfase.
- **GPS** (VK-172 u otro NMEA por USB): posición, altitud, satélites, mapa de la ubicación y
  ajuste de la hora de Windows (necesita abrir el programa como administrador).
- **Módulo de inclinación y movimiento** (ESP32 + MPU6050, firmware en
  `firmware/modulo_sensores`): inclinación del tubo y detector de golpes que no confunde el
  seguimiento ni los GoTo de la montura con un golpe. Gráfica logarítmica de los últimos 10 min.
- **MQTT** para domótica (Home Assistant, Node-RED): publica el estado y acepta órdenes; con
  Home Assistant los sensores e interruptores aparecen solos.
- **Vigilante**: si el programa se cierra por un error o se cuelga, se vuelve a abrir solo.
- **Aviso de versión nueva** en el panel (solo funciona si el repositorio es público).

Para probarlo sin hardware, elige «Simulador» como puerto del GPS y del módulo.

## Secuencias de encendido y apagado

Al arrancar el programa y conectar con el SV241, se ejecuta la **secuencia de encendido**:

1. USB-C + USB 1/2 (enfocador y montura) y espera 2 s.
2. USB 3/4/5 (cámaras) y espera 5 s.
3. DC1, la montura, y espera 3 s.
4. DC2, la cámara principal.

Como el programa arranca con Windows y N.I.N.A. tarda más en cargar, cuando N.I.N.A. busque los
dispositivos ya estarán alimentados.

Los pasos, el orden y las esperas se cambian en Ajustes › Secuencias. La de encendido también se
puede ejecutar cuando N.I.N.A. conecte el Switch Alpaca (opción en Ajustes). Las dos secuencias se
pueden lanzar con los botones del panel o desde N.I.N.A. con los interruptores 16 y 17, por
ejemplo al final de la sesión.

## Protocolo

El protocolo se dedujo del programa oficial de SVBONY y está **comprobado con un SV241 Pro
real**: lectura de sensores, encender, apagar y regular funcionan directamente, sin activar nada.
`sv241_prueba.py` se conserva solo como herramienta de diagnóstico.

Cierra N.I.N.A. (o desconecta en N.I.N.A. el driver ASCOM de SVBONY) y la app de SVBONY: el
puerto COM solo lo puede usar un programa a la vez. Con esta aplicación, N.I.N.A. ya no usa el
driver de SVBONY, sino el Switch Alpaca «SV241 Pro».

## N.I.N.A.

Equipo › Interruptor › elige el dispositivo Alpaca «SV241 Pro» (aparece con la búsqueda
automática). Interruptores que ofrece:

| Id | Qué es | Valores |
|----|--------|---------|
| 0-4 | DC1-DC5 | encendido / apagado |
| 5 | USB-C + USB 1/2 | encendido / apagado |
| 6 | USB 3/4/5 | encendido / apagado |
| 7 | Salida regulable | 0-15,3 V |
| 8, 9 | PWM1, PWM2 | 0-100 % |
| 10 | Calentador automático | encendido / apagado |
| 11-15 | Tensión, temperatura ambiente, humedad, punto de rocío, temperatura de la lente | solo lectura |
| 16 | Secuencia de encendido | 1 la lanza; vale 1 mientras se ejecuta |
| 17 | Secuencia de apagado | 1 la lanza; vale 1 mientras se ejecuta |

## Archivos

- Configuración: `%APPDATA%\SV241ControlCenter\config.json`
- Registros CSV: `%APPDATA%\SV241ControlCenter\registros\`
- Log: `%APPDATA%\SV241ControlCenter\sv241.log`

Con `--portable`, todo se guarda en una carpeta `datos` junto al programa.

## Estructura del código

```
sv241_control_center.py   arranque
sv241cc/protocolo.py      tramas, checksum y lectura de respuestas
sv241cc/dispositivo.py    SV241 real (pyserial) y simulador
sv241cc/config.py         configuración JSON
sv241cc/servicio.py       sondeo, calentador, registro CSV
sv241cc/web.py            panel web y API JSON
sv241cc/alpaca.py         Switch ASCOM Alpaca y discovery
sv241cc/static/index.html panel (asistente, panel, ajustes)
```

## Seguridad

El panel y el servidor Alpaca no tienen contraseña. Úsalos solo en tu red de casa. Si no
necesitas el móvil, marca «Panel solo para este PC» y «Alpaca solo para este PC» en Ajustes.
