# Investigacion de hardware y chipset

Este documento cubre la Fase 1: identificar el hardware de la lampara con el
menor riesgo posible, primero sin abrirla y despues por inspeccion fisica.

## Contexto del ecosistema

Las lamparas A60 RGB+CCT WiFi vendidas por marcas locales suelen ser productos
white-label basados en la plataforma Tuya/Smart Life. El fabricante final puede
cambiar el modulo WiFi entre lotes sin cambiar el SKU comercial. Por eso hay que
tratar `LINDA SMART A60-LED RGB` como una familia de posibles placas, no como un
pinout unico.

Familias mas probables:

| Familia | Modulos comunes | Firmware abierto | Senales distintivas |
| --- | --- | --- | --- |
| ESP8266/ESP8285 | TYWE2S, TYWE3S, TYLC, ESP-12F | Tasmota, ESPHome | `esptool.py` detecta chip; bootloader con GPIO0 a GND |
| BK7231T | WB2L, WB3L, WB2S, WB3S | OpenBeken, ESPHome/LibreTiny | UART1 en P10/P11; reset por CEN; Tuya WB |
| BK7231N | CB2L, CB3L, CBU, CB2S, CB3S | OpenBeken, ESPHome/LibreTiny | UART1 en P10/P11; BLE; Tuya CB/CBU |
| Realtek | WR1, WR2, WR3, WBR1, WBR3 | OpenBeken/LibreTiny parcial | CloudCutter solo si no parcheado y perfil existe |
| Otros | BL602, W800/W801, LN882H, T34 | OpenBeken parcial | Requiere confirmar por serigrafia |

## Identificacion no destructiva

### 1. Registrar el producto

Antes de enchufar:

```text
Marca: LINDA SMART
Modelo comercial: A60-LED RGB
Formato: A60 E27
Potencia: 9 W
Alimentacion: 220-240 V AC 50 Hz
QR/ficha: http://linda-smart.com/lampara-led-a60/
Fecha/lote/etiqueta: TODO_CONFIRMAR
App usada: TODO_CONFIRMAR
```

Guardar fotos de caja, etiqueta, QR y manual en:

```text
captures/photos/
```

### 2. Aislar red de pruebas

Usar una red IoT separada o un hotspot temporal. Idealmente:

- SSID corto, sin caracteres raros.
- Password temporal que no sea la del hogar.
- Sin acceso lateral a laptops/NAS.
- Captura desde una maquina en la misma red.

Si se va a crear un dump para compartir con proyectos publicos, emparejar la
lampara a un SSID dummy. Los dumps pueden contener credenciales.

### 3. Descubrir IP, MAC y puertos

En macOS:

```bash
arp -a | tee captures/pcap/arp-before.txt
ping -c 3 LAMPARA_IP
arp -a | tee captures/pcap/arp-after.txt
```

Con herramientas de red:

```bash
brew install nmap arp-scan
sudo arp-scan --localnet | tee captures/pcap/arp-scan.txt
nmap -Pn -sV -p 80,443,6666,6667,6668,6669,7000,8883 LAMPARA_IP \
  | tee captures/pcap/nmap-linda-a60.txt
```

Puertos Tuya frecuentes:

| Puerto | Uso esperado |
| --- | --- |
| UDP 6666/6667 | Descubrimiento LAN y broadcast cifrado |
| TCP 6668 | Protocolo local Tuya 3.x |
| UDP 7000 | Discovery adicional usado por TinyTuya |
| TCP 8883/443 | Salida a nube Tuya/MQTT/TLS, no siempre abierto localmente |

Confirmacion rapida con TinyTuya:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install tinytuya
python -m tinytuya scan | tee captures/pcap/tinytuya-scan.txt
```

TinyTuya suele mostrar IP, Device ID parcial/completo y version de protocolo
3.x si el dispositivo responde en la LAN.

### 4. Fingerprinting por MAC/OUI

El OUI puede orientar, pero no es prueba definitiva. Tuya puede usar MACs de
Beken, Espressif, Realtek o rangos administrados por el integrador.

```bash
python - <<'PY'
import sys
mac = sys.argv[1] if len(sys.argv) > 1 else "AA:BB:CC:DD:EE:FF"
print("OUI:", mac.upper().replace("-", ":")[:8])
PY AA:BB:CC:DD:EE:FF
```

Buscar el OUI en bases locales o con `nmap`/Wireshark. Si aparece Espressif,
aumenta la probabilidad de ESP8266/ESP8285. Si aparece Beken/Tuya/Realtek, no
alcanza para elegir firmware, pero ayuda a priorizar pruebas.

### 5. Captura de emparejamiento

Objetivo: identificar si usa Tuya, version de protocolo, endpoints y modo de
provisioning.

Captura con Wireshark:

```text
udp.port == 6666 || udp.port == 6667 || udp.port == 7000 ||
tcp.port == 6668 || tcp.port == 8883 || tcp.port == 443 ||
dns || mdns || ssdp
```

Captura con `tcpdump`:

```bash
sudo tcpdump -i en0 -w captures/pcap/linda-a60-pairing.pcapng \
  'udp port 6666 or udp port 6667 or udp port 7000 or tcp port 6668 or tcp port 8883 or tcp port 443'
```

Que observar:

- SSID AP temporal del dispositivo: `SmartLife-*`, `SL-*`, `A-*` o nombre de
  marca.
- Broadcasts UDP durante discovery.
- Conexion TCP local a 6668 desde la app o TinyTuya.
- DNS hacia dominios Tuya si esta emparejada con nube.
- Version de protocolo 3.1/3.3/3.4/3.5 reportada por TinyTuya.

### 6. Consultar firmware desde app/Tuya IoT

Si usa Smart Life/Tuya/Linda Smart compatible:

1. Abrir la app y entrar al dispositivo.
2. Ir a detalles o actualizacion.
3. Anotar version de "Main Module".
4. Anotar "Virtual ID" o Device ID.
5. Asociar la cuenta al proyecto Tuya IoT si se busca `local_key`.

La version de firmware es critica para CloudCutter: Tuya parcho SDKs desde 2022,
y hay listas de firmwares conocidos como no vulnerables.

## Identificacion destructiva/fisica

### Seguridad antes de abrir

No abrir ni soldar con la lampara conectada a red. Esperar, descargar
capacitores y medir. Para flasheo, alimentar solo el modulo WiFi con 3.3 V desde
USB-UART/fuente aislada.

Herramientas:

- Destornilladores finos, puas plasticas, espatula.
- Pistola de aire caliente o secador para ablandar adhesivo.
- Multimetro.
- Soldador fino, flux, estaño fino, cable kynar.
- USB-UART 3.3 V real. No usar 5 V.
- Fuente 3.3 V capaz de al menos 300-500 mA si el adaptador no alcanza.
- Pinzas, lupa/microscopio, cinta Kapton.

### Apertura

1. Marcar orientacion de difusor y cuerpo.
2. Calentar suavemente la union del difusor plastico.
3. Hacer palanca lenta, sin tocar la placa LED.
4. Fotografiar antes de desoldar o mover nada.
5. Buscar modulo WiFi metalico o PCB castellated.

Guardar:

```text
captures/photos/inside_top.jpg
captures/photos/wifi_module_front.jpg
captures/photos/wifi_module_back.jpg
captures/photos/led_driver_chip.jpg
```

### Que buscar en la placa

Modulo WiFi:

- `CB2L`, `CB3L`, `CBU`, `CB2S`, `CB3S`: normalmente BK7231N.
- `WB2L`, `WB3L`, `WB2S`, `WB3S`: normalmente BK7231T.
- `TYWE2S`, `TYWE3S`, `TYLC*`: normalmente ESP8266/ESP8285.
- `WR*`, `WBR*`: Realtek.

Driver LED:

- Cinco transistores/MOSFETs: probable PWM directo.
- IC `BP5758D`, `SM2135`, `SM2235`, `KP18058`: driver serie/I2C-like.
- Resistencias shunt grandes y bobina: fuente/driver LED, no confundir con MCU.

### Pinout BK7231N/BK7231T frecuente

Para modulos CB/CBU/WB con BK72xx, la UART de flashing es UART1:

| Senal modulo | Conectar a USB-UART |
| --- | --- |
| 3V3/VCC | 3.3 V |
| GND | GND |
| P10 / RX1 | TX del adaptador |
| P11 / TX1 | RX del adaptador |
| CEN / EN | Pulso a GND para reset/entrada bootloader |

Pines PWM frecuentes disponibles en modulos Tuya:

```text
P6, P7, P8, P9, P24, P26
```

En CB3L, la documentacion Tuya publica define VCC en pin 8, GND en pin 9,
RXD1/P10 en pin 15 y TXD1/P11 en pin 16. Tambien documenta PWM en P26, P24,
P6, P9, P8 y P7.

### Pinout ESP8266/ESP8285 frecuente

| Senal | Uso |
| --- | --- |
| 3V3 | Alimentacion 3.3 V |
| GND | Tierra comun |
| TX0 / GPIO1 | RX del adaptador |
| RX0 / GPIO3 | TX del adaptador |
| GPIO0 | A GND durante reset para modo bootloader |
| EN/CH_PD | Alto para habilitar chip |
| RST | Pulso a GND para reset |

### Deteccion de pines con multimetro

1. GND: continuidad con negativo de capacitor de baja tension o plano de tierra.
2. VCC 3.3 V: capacitor cercano al modulo; no alimentar aun.
3. TX: puede emitir logs al arrancar si conectas solo GND/RX del adaptador y
   alimentas el modulo con 3.3 V.
4. RX: entrada hacia MCU; confirmar por pinout de modulo.
5. CEN/RST/GPIO0: ubicar por datasheet/serigrafia antes de puentear.

No medir continuidad con la lampara conectada a AC.

## Mapeo de canales LED

Una vez flasheado firmware abierto:

1. Configurar todos los canales en 0.
2. Subir un canal a 5-10% con la lampara armada o al menos con difusor/ojos
   protegidos.
3. Registrar color visible: R, G, B, CW, WW.
4. Repetir para cada PWM o canal del driver.
5. Ajustar inversion si el canal queda encendido al 0%.

Plantilla de registro:

| Canal firmware | Pin fisico | Color observado | Invertido | Nota |
| --- | --- | --- | --- | --- |
| 1 | TODO_MEDIR | TODO_MEDIR | TODO | |
| 2 | TODO_MEDIR | TODO_MEDIR | TODO | |
| 3 | TODO_MEDIR | TODO_MEDIR | TODO | |
| 4 | TODO_MEDIR | TODO_MEDIR | TODO | |
| 5 | TODO_MEDIR | TODO_MEDIR | TODO | |

## Fuentes tecnicas

- Ficha Linda Smart A60 RGB: https://linda-smart.com/producto/bombilla-smart-a60-led-rgb/
- Tuya CB3L datasheet: https://developer.tuya.com/en/docs/iot/cb3l-module-datasheet?id=Kai51ngmrh3qm
- Tuya WB2L datasheet mirror: https://www.manualslib.com/manual/2894109/Tuya-Wb2l.html
- LibreTiny WB2L board: https://docs.libretiny.eu/boards/wb2l/
- LibreTiny CBU board: https://docs.libretiny.eu/boards/cbu/
- LibreTiny Beken BK72xx: https://docs.libretiny.eu/docs/platform/beken-72xx/
- Tuya CloudCutter README: https://github.com/tuya-cloudcutter/tuya-cloudcutter

