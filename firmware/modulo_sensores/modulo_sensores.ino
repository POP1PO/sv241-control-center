/******************************************************************************
 * modulo_sensores.ino - Módulo de sensores para SV241 Control Center
 * Autor: Roberto Ferrando
 *
 * Placa: ESP32 (probado para Seeed XIAO ESP32-S3; vale cualquier ESP32).
 * Sensores:
 *   - MPU6050 (placa GY-521) por I2C: inclinómetro y detector de movimiento.
 *   - GPS opcional (NEO-6M / NEO-M8N) por UART: sus frases NMEA se reenvían
 *     tal cual por el USB, así el programa ve GPS y acelerómetro en un solo puerto.
 *
 * Salida por USB (115200 baudios), una línea por mensaje:
 *   {"ax":0.0123,"ay":-0.0045,"az":0.9987}    aceleración en g, 25 veces por segundo
 *   $GNGGA,...                                 frases del GPS (si está conectado)
 *   {"error":"mpu6050"}                        si no encuentra el MPU6050
 *
 * No necesita librerías: solo Wire (incluida con el ESP32).
 *
 * Conexiones (XIAO ESP32-S3; cambia los pines abajo si usas otra placa):
 *   MPU6050  VCC->3V3  GND->GND  SDA->D4 (GPIO5)  SCL->D5 (GPIO6)
 *   GPS      VCC->3V3/5V  GND->GND  TX->D7 (GPIO44)  RX->D6 (GPIO43)
 *****************************************************************************/
#include <Wire.h>

#define PIN_SDA     5
#define PIN_SCL     6
#define PIN_GPS_RX  44      // entra el TX del GPS
#define PIN_GPS_TX  43      // sale hacia el RX del GPS
#define GPS_BAUDIOS 9600
#define HZ_MUESTRAS 25

const uint8_t MPU = 0x68;
bool mpuOk = false;
char lineaGps[100];
uint8_t nGps = 0;

bool escribir(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

bool iniciarMpu() {
  if (!escribir(0x6B, 0x00)) return false;   // despertar, reloj interno
  escribir(0x1A, 0x03);                       // filtro paso bajo ~44 Hz
  escribir(0x1C, 0x00);                       // acelerómetro ±2 g (16384 LSB/g)
  return true;
}

bool leerAcel(float &ax, float &ay, float &az) {
  Wire.beginTransmission(MPU);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(MPU, (uint8_t)6) != 6) return false;
  int16_t x = (Wire.read() << 8) | Wire.read();
  int16_t y = (Wire.read() << 8) | Wire.read();
  int16_t z = (Wire.read() << 8) | Wire.read();
  ax = x / 16384.0f; ay = y / 16384.0f; az = z / 16384.0f;
  return true;
}

void setup() {
  Serial.begin(115200);
  Serial1.begin(GPS_BAUDIOS, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);
  mpuOk = iniciarMpu();
}

void loop() {
  // GPS: reenviar cada frase completa
  while (Serial1.available()) {
    char c = Serial1.read();
    if (c == '\n') {
      lineaGps[nGps] = 0;
      if (nGps > 6 && lineaGps[0] == '$') Serial.println(lineaGps);
      nGps = 0;
    } else if (c != '\r' && nGps < sizeof(lineaGps) - 1) {
      lineaGps[nGps++] = c;
    } else if (nGps >= sizeof(lineaGps) - 1) {
      nGps = 0;                               // línea demasiado larga: se descarta
    }
  }

  // Acelerómetro
  static uint32_t ultima = 0, ultimoReintento = 0;
  uint32_t ahora = millis();
  if (ahora - ultima >= 1000 / HZ_MUESTRAS) {
    ultima = ahora;
    float ax, ay, az;
    if (mpuOk && leerAcel(ax, ay, az)) {
      Serial.printf("{\"ax\":%.4f,\"ay\":%.4f,\"az\":%.4f}\n", ax, ay, az);
    } else if (ahora - ultimoReintento > 2000) {
      ultimoReintento = ahora;
      mpuOk = iniciarMpu();
      if (!mpuOk) Serial.println("{\"error\":\"mpu6050\"}");
    }
  }
}
