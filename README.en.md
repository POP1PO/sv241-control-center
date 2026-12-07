<p align="center"><img src="recursos/logo.png" width="128" alt="SV241 Control Center"></p>

# SV241 Control Center

[Español](README.md) · **English**

A Windows program that controls the **SVBONY SV241 Pro** power box from a web panel (on your PC,
phone or tablet) and from **N.I.N.A.** as an ASCOM Alpaca switch. It also adds observatory features
inspired by the PrimaLuceLab EAGLE computers: Sun times, automatic actions at dusk, GPS, bump
detection, home automation over MQTT and more.

Author: **Roberto Ferrando**

---

## Screenshots

Screenshots of the program running in simulator mode (no box connected). The interface is shown in
Spanish; it can be switched to English.

**Main panel**: sensors, outputs, sequences, adjustable outputs, automatic heater and history.

<img src="docs/capturas/panel.png" alt="SV241 Control Center main panel">

<table>
<tr>
<td width="72%"><b>Red night mode</b>, to keep your dark adaptation.<br><img src="docs/capturas/panel-nocturno.png" alt="Panel in red night mode"></td>
<td width="28%"><b>On a phone</b><br><img src="docs/capturas/movil.png" alt="Panel on a phone"></td>
</tr>
</table>

**First-run wizard**: pick the COM port; the SV241's CH340 is highlighted.

<img src="docs/capturas/asistente.png" alt="First-run wizard">

**Settings › Sequences**: power on and off in order, with waits between steps.

<img src="docs/capturas/ajustes-secuencias.png" alt="Power-on and power-off sequence settings">

**In N.I.N.A.** (Equipment › Switch): the SV241 shows up as "SV241 Pro", with named outputs and sensors.

<img src="docs/capturas/nina-switch.png" alt="SV241 Pro connected as a switch in N.I.N.A.">

---

## Contents

1. [What it is for](#what-it-is-for)
2. [What you need](#what-you-need)
3. [Installation](#installation)
4. [First steps](#first-steps)
5. [The panel](#the-panel)
6. [Using it with N.I.N.A.](#using-it-with-nina)
7. [Power-on and power-off sequences](#power-on-and-power-off-sequences)
8. [Fully automatic start-up](#fully-automatic-start-up)
9. [Observatory: Sun, GPS and motion](#observatory-sun-gps-and-motion)
10. [ESP32 sensor module (optional)](#esp32-sensor-module-optional)
11. [Home automation (MQTT and Home Assistant)](#home-automation-mqtt-and-home-assistant)
12. [Watchdog and update notices](#watchdog-and-update-notices)
13. [Files and data](#files-and-data)
14. [Troubleshooting](#troubleshooting)
15. [For developers](#for-developers)
16. [Security](#security)

---

## What it is for

- **Control the SV241 Pro without the official app**: switch outputs DC1–DC5 and the USB groups
  on and off, set the adjustable output (0–15.3 V) and the PWM1/PWM2 dew heater bands.
- **Let N.I.N.A. see it as a switch** (Equipment › Switch) without the SVBONY driver: it works over
  Alpaca on the same PC.
- **Have your gear powered before N.I.N.A. needs it**: it starts with Windows in the background and
  powers the outputs in order (USB, mount, camera…).
- **Automatic dew heater**: keeps the lens above the dew point.
- **Automate the night**: power the gear on at the end of twilight, off at dawn, enable the
  heater, open N.I.N.A.…
- **Watch over the telescope**: tube tilt and an alert if something bumps it (with the optional module).
- **Plug it into your home automation** (Home Assistant, Node-RED) over MQTT.
- **Keep a log** of voltage, temperatures and humidity that opens directly in Excel.

Available in **Spanish** (default) and **English**.

## What you need

### Required

| What | Details |
|------|---------|
| SVBONY SV241 Pro | Connected to the PC over USB. It uses a CH340 chip; Windows 10/11 usually installs the driver by itself. |
| PC with Windows 10 or 11 | 64-bit. A mini PC on the telescope works fine (e.g. a Radxa X4 or a NUC). |
| Web browser | Edge, Chrome, Brave or Firefox, to view the panel. |

**No Python installation needed**: the `.exe` includes everything.

### Optional

| What | Why |
|------|-----|
| N.I.N.A. 3.x | Control the outputs from your imaging sequences. |
| USB GPS (e.g. VK-172 u-blox 7) | Observatory position and altitude, exact time. |
| ESP32 + MPU6050 module | Inclinometer and bump detector. See [below](#esp32-sensor-module-optional). |
| MQTT server | Home automation (Home Assistant has one: the Mosquitto add-on). |
| Internet | Only for the location map and the new-version notice. Everything else works offline. |

## Installation

1. Go to **[Releases](../../releases)** and download `SV241ControlCenter.exe` (release
   `control-center-ultimo`).
2. **Double-click** it. The program:
   - copies itself to `%LOCALAPPDATA%\Programs\SV241ControlCenter` (no administrator rights needed),
   - creates a "SV241 Control Center" shortcut in the Start menu,
   - adds itself to Windows startup,
   - and keeps running in the background.
3. From then on it starts with Windows **without opening any window**. Open the panel from the
   Start menu.

> **Windows SmartScreen warning**: the `.exe` is not digitally signed, so the first time you may see
> "Windows protected your PC". Click **More info › Run anyway**. Some antivirus programs may also
> distrust programs built with PyInstaller.

**Update**: download the new `.exe` and open it the same way. It replaces the old one and keeps
your settings.

**Uninstall**: panel › Settings › About › **Uninstall**. It removes the program, the Start menu
shortcut and Windows startup. Settings and logs are kept in `%APPDATA%\SV241ControlCenter` in case
you reinstall.

## First steps

Before starting, **close the official SVBONY app and its ASCOM driver**: only one program at a time
can use the COM port.

The first time, a three-step **setup wizard** opens:

1. **Language and COM port** of the SV241. "Automatic" looks for the CH340 chip at every start.
   "Test selected port" checks that it answers.
2. **Output names** (Mount, Main camera…). They are shown in the panel and in N.I.N.A.
3. **N.I.N.A. and panel**: power on in order at start-up, open N.I.N.A. automatically, enable the
   Alpaca Switch and allow access from your phone.

Everything can be changed later in **Settings**. Hover over the **ⓘ** symbol next to each option
to see an explanation.

## The panel

Address: `http://localhost:8241` (from a phone or tablet, `http://PC-IP:8241`).

- **Sensors**: input voltage, power, ambient temperature, humidity, dew point and lens temperature.
- **Outputs**: switch each one on or off, or all at once.
- **Adjustable outputs**: 0–15.3 V output and PWM1/PWM2 bands in %.
- **Automatic heater**: adjusts the band from the dew point and the chosen margin.
- **History**: chart of temperatures and dew point (15 min or 1 h).
- **Sequences**: buttons to power on and off in order.
- **Observatory**: Sun and twilight, GPS and map, tilt and bumps.
- **Diagnostics and events**: connection status and everything that happens.
- **Night mode**: everything in red to keep your dark adaptation.

## Using it with N.I.N.A.

1. In N.I.N.A.: **Equipment › Switch**, search and choose **"SV241 Pro"** (Alpaca).
2. Connect. No Wi-Fi needed: the Alpaca server runs on the same PC, on port **11112**.

Switches it provides:

| Id | What | Values |
|----|------|--------|
| 0–4 | DC1–DC5 | on / off |
| 5 | USB-C + USB 1/2 | on / off |
| 6 | USB 3/4/5 | on / off |
| 7 | Adjustable output | 0–15.3 V |
| 8, 9 | PWM1, PWM2 | 0–100 % |
| 10 | Automatic heater | on / off |
| 11–15 | Voltage, ambient temperature, humidity, dew point, lens temperature | read only |
| 16 | Power-on sequence | 1 starts it; reads 1 while running |
| 17 | Power-off sequence | 1 starts it; reads 1 while running |

The panel and N.I.N.A. work at the same time. N.I.N.A. shows the names you set in the wizard (in
the chosen language, after restarting the program).

## Power-on and power-off sequences

The default **power-on sequence** is:

1. USB-C + USB 1/2 (focuser and mount), wait 2 s.
2. USB 3/4/5 (cameras), wait 5 s.
3. DC1, the mount, wait 3 s.
4. DC2, the main camera.

It can run when the program starts, when N.I.N.A. connects the switch, from the panel button, from
N.I.N.A. (switch 16) or as an automatic action at dusk. The **power-off** sequence does the
opposite. Steps, order and waits are changed in Settings › Sequences.

## Fully automatic start-up

1. Install the `.exe` (it is added to Windows startup).
2. Settings › N.I.N.A. and panel: tick **"Open N.I.N.A. once the equipment is on"** and check the
   path to `NINA.exe` with **Check**.
3. Optional: your profile ID (N.I.N.A. › Options › General) and an advanced sequence file that
   connects the gear, with "Start that sequence automatically".

When the PC starts: Windows → SV241 Control Center → USB, mount and camera in order → wait →
N.I.N.A. opens with your profile and sequence. **Don't also add N.I.N.A. to Windows startup**: this
program opens it at the right moment.

## Observatory: Sun, GPS and motion

Set up in Settings › **Observatory**.

### Sun, twilight and automatic actions

From the observatory location (typed in or taken from the GPS) it works out, for each night,
sunset, the end of civil, nautical and astronomical twilight, their start at dawn, and sunrise.

**Automatic actions** run at one of those moments, with a margin of minutes before or after:

- power-on or power-off sequence,
- enable or disable the automatic heater,
- open N.I.N.A.

Example: "end of civil twilight + 0 min → power-on sequence" and "start of civil twilight →
power-off sequence". Remember to tick "Enable automatic actions".

### GPS

Any GPS that sends NMEA sentences over a COM port (e.g. the **VK-172**). The panel shows
satellites, position, altitude, a map of the location and the difference with the PC clock.

- **Set the Windows clock** from the GPS: button in the panel, or automatic option. Windows only
  allows it if the program runs **as administrator**.
- **If the VK-172 doesn't show up as a COM port**: Windows Update installs a u-blox "sensor driver"
  that hides the port. In Device Manager, uninstall the u-blox device ticking "Attempt to remove the
  driver", unplug it, restart and plug it back in: it will show up as "USB Serial Device (COMx)".
  It may happen again after a major Windows update.

### Tilt and motion

With the [ESP32 module](#esp32-sensor-module-optional):

- **Tilt** of the tube relative to the horizon ("Zero the tilt" button to calibrate).
- **Bump detector**: alerts you to jolts from wind, a pulling cable or a knock, **without mistaking
  them for the mount's tracking or GoTo moves**. Adjustable threshold (50 mg by default) and a chart
  of the last 10 minutes.

> To try everything without hardware, choose **"Simulator"** as the GPS and module port.

## ESP32 sensor module (optional)

A home-made module that gives tilt, bumps and (optionally) GPS over a single USB cable.

### Parts

| Part | Notes |
|------|-------|
| ESP32 board | The firmware has the pins for the **Seeed XIAO ESP32-S3**; any ESP32 works if you change the pins. |
| MPU6050 (GY-521 board) | Accelerometer. |
| NEO-6M or NEO-M8N GPS | Optional. Its data is forwarded over the same USB. |
| Wires and a box | The box must be **fixed to the tube or the mount**. |

### Wiring (XIAO ESP32-S3)

| MPU6050 | ESP32 | | GPS | ESP32 |
|---------|-------|-|-----|-------|
| VCC | 3V3 | | VCC | 3V3 / 5V |
| GND | GND | | GND | GND |
| SDA | D4 (GPIO5) | | TX | D7 (GPIO44) |
| SCL | D5 (GPIO6) | | RX | D6 (GPIO43) |

### Flashing the firmware

1. Install the [Arduino IDE](https://www.arduino.cc/en/software) and the **esp32** board support
   (by Espressif) from the Boards Manager.
2. Open `firmware/modulo_sensores/modulo_sensores.ino`. No libraries needed.
3. Choose your board and its port, and click **Upload**.
4. In Settings › Observatory, choose the module's port. If it carries the GPS, choose the same port
   as the GPS port too.

The module sends a `{"ax":…,"ay":…,"az":…}` line (acceleration in g) 25 times per second and
forwards the GPS NMEA sentences.

## Home automation (MQTT and Home Assistant)

Settings › **Home automation**: server, port (1883), user and password.

- It publishes the status every few seconds to `sv241/estado` (JSON).
- It accepts commands:
  - `sv241/salida/N/set` with `ON` or `OFF` (N = 0–6),
  - `sv241/secuencia/set` with `encendido` (power on), `apagado` (power off) or `cancelar` (cancel).
- With **"Announce to Home Assistant"**, the SV241 appears in Home Assistant by itself, with its
  sensors (voltage, power, temperatures, humidity, dew point) and its 7 switches.

The `sv241` prefix can be changed (useful if you have more than one box).

## Watchdog and update notices

In Settings › About:

- **Watchdog**: if the program crashes or stops responding for a minute, it reopens by itself. If
  you close or uninstall it yourself, it doesn't reopen.
- **New-version notice**: every 6 hours it checks GitHub for a newer build and shows a notice in
  the panel. It only works if the repository is public.
- **Start with Windows**, **Close the program** and **Uninstall**.
- **Logo**: choose between three designs (Power and star, Moon and bolt, Observatory); in night mode it turns red.

## Files and data

| What | Where |
|------|-------|
| Program | `%LOCALAPPDATA%\Programs\SV241ControlCenter\` |
| Settings | `%APPDATA%\SV241ControlCenter\config.json` |
| CSV logs (one per day) | `%APPDATA%\SV241ControlCenter\registros\` |
| Log file | `%APPDATA%\SV241ControlCenter\sv241.log` |

Network ports: panel **8241**, Alpaca **11112** (11111 is left free for PwrBox5 Control Center),
Alpaca discovery over UDP **32227**.

## Troubleshooting

| Problem | Solution |
|---------|----------|
| The SV241 isn't found | Close the SVBONY app, its driver in N.I.N.A. and any serial terminal. Check in Device Manager that a "USB-SERIAL CH340 (COMx)" appears. |
| N.I.N.A. doesn't find "SV241 Pro" | Make sure the program is running (open the panel from the Start menu) and the Alpaca Switch is enabled. If the firewall asks, allow access. |
| The panel doesn't open from a phone | Untick "Panel only for this PC", restart the program and use the PC's IP address. |
| The GPS has no COM port | See the VK-172 note under [GPS](#gps). |
| The clock isn't set | Run the program as administrator. |
| The map doesn't show | It needs internet. |
| SmartScreen or antivirus blocks the `.exe` | See the note under [Installation](#installation). |

## For developers

Requirements: Python 3.10+ and `pip install -r requirements.txt` (pyserial).

```
python sv241_control_center.py                 normal
python sv241_control_center.py --simulador     without the box (simulated data)
python sv241_control_center.py --portable      keeps everything in a "datos" folder
python sv241_control_center.py --sin-navegador doesn't open the panel
```

GitHub Actions builds the `.exe` with PyInstaller on every change and publishes it in Releases.

```
sv241_control_center.py    start-up, installation and watchdog
sv241cc/protocolo.py       SV241 frames and checksum
sv241cc/dispositivo.py     real SV241 (pyserial) and simulator
sv241cc/servicio.py        polling, heater, sequences, automation, logging
sv241cc/alpaca.py          ASCOM Alpaca Switch and discovery
sv241cc/web.py             web panel and JSON API
sv241cc/solar.py           Sun position and twilight
sv241cc/sensores.py        GPS (NMEA), inclinometer and bump detector
sv241cc/mqtt.py            MQTT client and Home Assistant
sv241cc/actualizaciones.py new-version notice
sv241cc/instalacion.py     self-install, shortcuts, uninstall
sv241cc/i18n.py            translations (Spanish / English)
sv241cc/static/index.html  panel (wizard, panel and settings)
firmware/modulo_sensores/  ESP32 + MPU6050 module firmware
```

The SV241 protocol was worked out from the official SVBONY software and has been **tested with a
real SV241 Pro**. `sv241_prueba.py` remains as a diagnostic tool.

## Security

The panel, the Alpaca server and MQTT **have no password of their own**: use them only on your
home network. If you don't need phone access, tick "Panel only for this PC" and "Alpaca only for
this PC" in Settings.

---

SVBONY, N.I.N.A., PrimaLuceLab and EAGLE are trademarks of their respective owners. This project is
not affiliated with them.
