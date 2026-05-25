# Guia de explotacion y flasheo local

Este documento cubre la Fase 2: OTA cuando sea posible y UART/serial como ruta
confiable. El principio rector es simple: primero backup completo, despues
escritura.

## Matriz de decision

| Resultado de identificacion | Probar OTA | Ruta recomendada | Firmware |
| --- | --- | --- | --- |
| ESP8266/ESP8285 antiguo Tuya | Tuya-Convert solo si firmware viejo | UART `esptool.py` | Tasmota o ESPHome |
| BK7231N/BK7231T no parcheado | Tuya CloudCutter | UART `ltchiptool` si OTA falla | OpenBeken o ESPHome/LibreTiny |
| BK7231N/BK7231T parcheado | No insistir | UART `ltchiptool` | OpenBeken o ESPHome/LibreTiny |
| Realtek RTL8710/RTL8720 | CloudCutter si perfil compatible | Ver LibreTiny/OpenBeken | LibreTiny/OpenBeken parcial |
| Chip desconocido | No flashear | Investigar fisicamente | Stock + API local |

## Preparacion comun

```bash
cd /Users/Daniel/Documents/home_hack/linda-smart-reverse-engineering
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Detectar puerto serial en macOS:

```bash
ls /dev/cu.* /dev/tty.* | sort
```

Crear nombre de backup:

```bash
export DATE_TAG="$(date +%F_%H%M)"
export PORT="/dev/cu.usbserial-XXXX"   # cambiar
```

## Metodo OTA: Tuya-Convert para ESP antiguos

Tuya-Convert fue util para dispositivos Tuya ESP8266/ESP8285 antiguos. En
firmwares modernos suele fallar por parches de Tuya y no sirve para Beken.

Usar solo si:

- El modulo confirmado es ESP8266/ESP8285.
- La lampara no fue actualizada recientemente.
- Aceptas que el intento puede fallar sin indicar el chipset exacto.

Comandos en una maquina Linux con WiFi capaz de AP:

```bash
git clone https://github.com/ct-Open-Source/tuya-convert.git
cd tuya-convert
./install_prereq.sh
./start_flash.sh
```

Si el log muestra problemas de PSK/parche o el dispositivo no entra al flujo, no
conviene insistir. Pasar a UART.

## Metodo OTA: Tuya CloudCutter para Beken/Realtek

CloudCutter ataca firmwares Tuya vulnerables y puede:

1. Cortar la nube dejando firmware stock con claves locales nuevas.
2. Flashear firmware custom OTA, por ejemplo OpenBeken o ESPHome Kickstart.

Aplica principalmente a:

- BK7231T: `WB2S`, `WB3S`, `WB2L`, `WB3L`.
- BK7231N: `CB2S`, `CB3S`, `CB2L`, `CB3L`, `CBU`.
- Algunos Realtek RTL8710BN/RTL8720CF si perfil y firmware son compatibles.

No aplica a:

- ESP8266/ESP8285.
- Firmwares Tuya parcheados.
- Dispositivos sin perfil compatible, salvo que construyas perfil a partir de
  dump completo.

### Requisitos

- Ubuntu no virtualizado o Linux con NetworkManager.
- Adaptador WiFi compatible con modo AP.
- Docker instalado y usuario en grupo `docker`.
- Lampara en modo AP lento.
- Firmware version/profile conocido o elegido por version.

Instalacion:

```bash
git clone https://github.com/tuya-cloudcutter/tuya-cloudcutter.git
cd tuya-cloudcutter
```

Modo interactivo:

```bash
sudo ./tuya-cloudcutter.sh -r
```

Corte de nube sin firmware custom:

```bash
sudo ./tuya-cloudcutter.sh -r -s 'SSID_PRUEBA' 'PASSWORD_PRUEBA'
```

Flasheo con firmware custom:

```bash
mkdir -p custom-firmware
cp /ruta/a/OpenBK7231N_*.rbl custom-firmware/
sudo ./tuya-cloudcutter.sh -r -f OpenBK7231N_XXXX.rbl
```

Con perfil explicito:

```bash
sudo ./tuya-cloudcutter.sh \
  -p nombre-del-perfil-cloudcutter \
  -f custom-firmware/firmware.ota.ug.bin
```

Para ESPHome/LibreTiny via CloudCutter, usar el archivo de build con `OTA` y
`UG` en el nombre:

```text
image_bk7231n_app.ota.ug.bin
image_bk7231t_app.ota.ug.bin
```

### Como verificar vulnerabilidad

1. Ver firmware en app: Detalles -> Actualizacion -> Main Module.
2. Buscar perfil por modelo o por version.
3. Revisar lista de firmwares parcheados.
4. Si no hay perfil, hacer backup UART antes de pedir soporte o crear perfil.
5. Si CloudCutter falla por firmware parcheado, parar y usar UART.

CloudCutter advierte que al cortar la nube el dispositivo deja de usar la app y
servidores Tuya. Esto es deseado para control local, pero hay que asumirlo antes
de ejecutarlo.

## Metodo fisico: UART/Serial

### Cableado seguro

Nunca conectar AC durante UART. Alimentar la logica con 3.3 V aislado.

USB-UART a modulo:

```text
USB-UART 3.3V  -> VCC/3V3 del modulo
USB-UART GND   -> GND del modulo
USB-UART TX    -> RX del modulo
USB-UART RX    -> TX del modulo
```

BK7231:

```text
P10/RX1 <- TX adaptador
P11/TX1 -> RX adaptador
CEN     -> pulso a GND cuando el flasher intenta conectar
```

ESP8266:

```text
GPIO0 -> GND durante reset/encendido
EN/CH_PD -> 3.3 V si no esta pull-up
RST -> pulso a GND para reset
```

### Backup ESP8266/ESP8285

Identificar flash:

```bash
esptool.py --port "$PORT" --baud 115200 flash_id
```

Leer 1 MiB, 2 MiB y 4 MiB solo si corresponde. Si no estas seguro, empezar con
`flash_id` y usar el tamano detectado.

```bash
esptool.py --chip esp8266 --port "$PORT" --baud 115200 \
  read_flash 0x00000 0x400000 \
  "firmware/backups/linda-a60-esp8266-4m-$DATE_TAG.bin"

shasum -a 256 "firmware/backups/linda-a60-esp8266-4m-$DATE_TAG.bin" \
  | tee "firmware/backups/linda-a60-esp8266-4m-$DATE_TAG.bin.sha256"
```

Solo despues de validar backup:

```bash
esptool.py --chip esp8266 --port "$PORT" erase_flash
esptool.py --chip esp8266 --port "$PORT" write_flash \
  -fm dout -fs detect 0x0 firmware/tasmota.bin
```

Notas:

- Para Tasmota inicial en ESP8266 suele usarse `tasmota-lite.bin` o
  `tasmota.bin`.
- Si el chip es ESP8285, el flash esta integrado; `esptool.py` lo detecta.
- Si el dispositivo no arranca tras flash, probar modo `dout`.

### Backup BK7231N/BK7231T con ltchiptool

Instalar:

```bash
pip install ltchiptool
ltchiptool list families | tee tools/ltchiptool-families.txt
```

Conectar VCC/GND/TX/RX. Ejecutar el read y resetear por CEN cuando el programa
intente conectar:

```bash
# BK7231N
ltchiptool flash read bk7231n \
  "firmware/backups/linda-a60-bk7231n-2m-$DATE_TAG.bin" \
  -d "$PORT" -b 460800

# BK7231T
ltchiptool flash read bk7231t \
  "firmware/backups/linda-a60-bk7231t-2m-$DATE_TAG.bin" \
  -d "$PORT" -b 460800
```

Validar tamano esperado:

```bash
ls -lh firmware/backups/linda-a60-bk7231*-2m-"$DATE_TAG".bin
wc -c firmware/backups/linda-a60-bk7231*-2m-"$DATE_TAG".bin
shasum -a 256 firmware/backups/linda-a60-bk7231*-2m-"$DATE_TAG".bin \
  | tee firmware/backups/linda-a60-bk7231-"$DATE_TAG".sha256
```

Un dump BK7231 tipico completo mide 2,097,152 bytes.

Tambien existe `bk7231tools`:

```bash
pip install bk7231tools
bk7231tools read_flash -d "$PORT" \
  "firmware/backups/linda-a60-bk7231-2m-$DATE_TAG.bin"
```

### Flashear OpenBeken por UART

Descargar el binario correcto para el chip:

- BK7231N: `OpenBK7231N_*.rbl` o paquete aceptado por la herramienta.
- BK7231T: `OpenBK7231T_*.rbl`.

Con `ltchiptool`:

```bash
ltchiptool flash write firmware/OpenBK7231N_XXXX.rbl -d "$PORT" -b 460800
```

Si la herramienta no detecta el archivo, usar GUI de `ltchiptool` o
BK7231GUIFlashTool y seleccionar el chip exacto. Para BK7231N no usar imagen T,
y para BK7231T no usar imagen N.

### Flashear ESPHome/LibreTiny por UART

Compilar:

```bash
esphome compile config/esphome_linda_a60_bk7231n_rgbcct_pwm.yaml
```

Usar el `.uf2` generado o subir directo:

```bash
esphome run config/esphome_linda_a60_bk7231n_rgbcct_pwm.yaml --device "$PORT"
```

Si se usa `ltchiptool`, elegir el `.uf2` del directorio de build:

```bash
find . -name '*.uf2' -print
ltchiptool flash write ./.esphome/build/linda-a60-bk7231n/.pioenvs/*/firmware.uf2 \
  -d "$PORT" -b 460800
```

### Despues del flasheo

1. Desconectar USB.
2. Armar mecanicamente lo minimo para evitar contacto accidental.
3. Alimentar de forma normal solo si no hay cables UART conectados.
4. Buscar AP de firmware nuevo:
   - Tasmota: `tasmota-xxxx`
   - OpenBeken: `OpenBK...`
   - ESPHome: fallback AP definido en YAML
5. Configurar WiFi/MQTT/API.
6. Mapear canales LED.

## Recuperacion y errores comunes

| Sintoma | Causa probable | Accion |
| --- | --- | --- |
| No responde UART | TX/RX cruzados mal, CEN mal, energia debil | Rehacer cableado, bajar baud a 115200 |
| Lee pero falla escribiendo | Fuente 3.3 V insuficiente | Fuente externa 3.3 V aislada, GND comun |
| Colores mezclados | Orden de canales distinto | Remap en ESPHome/OpenBeken/Tasmota |
| Canal queda encendido al apagar | PWM invertido o pin equivocado | Usar variante `_n`/inversion o corregir template |
| CloudCutter no encuentra perfil | Firmware/lote no soportado | Backup UART y crear perfil |
| CloudCutter dice parcheado | SDK Tuya nuevo | UART |

## Fuentes

- Tasmota Getting Started: https://tasmota.github.io/docs/Getting-Started/
- Tasmota esptool backup/write: https://tasmota.github.io/docs/Esptool/
- LibreTiny Beken BK72xx flashing: https://docs.libretiny.eu/docs/platform/beken-72xx/
- ltchiptool manual: https://docs.libretiny.eu/docs/flashing/tools/ltchiptool/
- ESPHome LibreTiny flashing: https://docs.libretiny.eu/docs/flashing/esphome/
- Tuya CloudCutter: https://github.com/tuya-cloudcutter/tuya-cloudcutter
- CloudCutter instructions: https://raw.githubusercontent.com/tuya-cloudcutter/tuya-cloudcutter/main/INSTRUCTIONS.md
- CloudCutter patched firmware list: https://github.com/tuya-cloudcutter/tuya-cloudcutter/wiki/Known-Patched-Firmware

