# Alternativas de firmware open-source

Este documento cubre la Fase 3: elegir firmware segun el chipset y el modo de
control deseado.

## Resumen ejecutivo

| Firmware | Mejor caso de uso | Chips | Integracion | Riesgos |
| --- | --- | --- | --- | --- |
| Tasmota | ESP8266/ESP8285 con MQTT y templates maduros | ESP8266, ESP8285, ESP32 | MQTT, HTTP, Web UI | No usar en BK7231 clasico; pin template depende de GPIO real |
| ESPHome | Home Assistant con YAML declarativo y API nativa | ESP; BK72xx/RTL via LibreTiny | Native API, MQTT opcional, OTA | LibreTiny aun puede tener bordes en drivers/pines |
| OpenBeken | Beken/Realtek/Tuya no-ESP, estilo Tasmota | BK7231T/N, BL602, W800, RTL, etc. | MQTT, Web UI, HA discovery | Comandos/pin roles requieren mapeo cuidadoso |

## Decision por chipset

### Si es ESP8266/ESP8285

Prioridad:

1. Tasmota si queres MQTT, consola web y templates.
2. ESPHome si Home Assistant es el centro y preferis YAML/API nativa.

Ventajas de Tasmota:

- Muy maduro para ESP.
- Templates JSON para GPIO.
- Consola `Backlog`, MQTT estable, reglas y comandos.
- Recuperacion sencilla por serial.

Ventajas de ESPHome:

- Configuracion versionable en YAML.
- API nativa con Home Assistant.
- Automatizaciones declarativas.
- Facil de mantener si ya usas ESPHome.

### Si es BK7231N/BK7231T

Prioridad:

1. OpenBeken para primera liberacion, diagnostico rapido y Web UI.
2. ESPHome/LibreTiny si queres integracion Home Assistant nativa.

Ventajas de OpenBeken:

- Pensado para modulos Tuya no-ESP.
- Compatible con CloudCutter en muchos perfiles.
- Web UI para probar pines, canales y drivers LED.
- MQTT y discovery para Home Assistant.
- Buen soporte para drivers de lamparas Tuya como BP5758D/SM2135/SM2235.

Ventajas de ESPHome/LibreTiny:

- YAML reproducible.
- Misma experiencia que ESPHome en ESP.
- API nativa y OTA desde Home Assistant.
- Buena opcion final cuando ya tenes pinout y driver confirmados.

### Si es Realtek u otro chip

OpenBeken o LibreTiny pueden funcionar, pero confirmar soporte exacto antes de
flashear. Si no hay soporte claro, mantener firmware stock con TinyTuya/localtuya
hasta tener dump, fotos y chip confirmado.

## Tipos de control LED

### 5 canales PWM directos

La placa usa cinco salidas PWM para:

```text
Red, Green, Blue, Cold White, Warm White
```

Esto encaja bien con:

- Tasmota `PWM1..PWM5` en ESP.
- ESPHome `rgbww`.
- OpenBeken `SetPinRole PIN PWM` y `SetPinChannel`.

Archivos incluidos:

- `config/esphome_linda_a60_esp8266_rgbcct_pwm.yaml`
- `config/esphome_linda_a60_bk7231n_rgbcct_pwm.yaml`
- `config/openbeken_autoexec_pwm.example.bat`
- `config/tasmota_template_rgbcct_pwm.example.json`

### Driver LED dedicado

La placa usa un IC que recibe datos/clock o protocolo similar:

```text
BP5758D, SM2135, SM2235, KP18058 o similar
```

Esto reduce pines usados por el MCU y es comun en lamparas compactas.

OpenBeken suele ser la ruta mas rapida para probar estos drivers. Para ESPHome,
verificar que exista componente compatible con ese driver y chip.

Archivo incluido:

- `config/openbeken_autoexec_bp5758d.example.bat`

## Plantilla ESPHome para RGB+CCT

La forma conceptual es:

```yaml
output:
  - platform: libretiny_pwm
    id: pwm_red
    pin: P7

light:
  - platform: rgbww
    red: pwm_red
    green: pwm_green
    blue: pwm_blue
    cold_white: pwm_cold_white
    warm_white: pwm_warm_white
    cold_white_color_temperature: 6500 K
    warm_white_color_temperature: 2700 K
```

En ESP8266 cambiar `libretiny_pwm` por `esp8266_pwm` y `P7` por GPIO real.

## Plantilla Tasmota para RGB+CCT

Tasmota usa un JSON de template que asigna funciones a GPIO. El archivo:

```text
config/tasmota_template_rgbcct_pwm.example.json
```

es un punto de partida para ESP, no para BK7231. Despues de aplicar template:

```text
Module 0
SetOption37 128
PWMFrequency 1000
SaveData 1
Restart 1
```

`SetOption37` ayuda con el remapeo de canales de color en luces PWM, pero el
orden exacto debe confirmarse por prueba de canales.

## Plantilla OpenBeken

PWM directo:

```text
ClearIO
backlog SetPinRole 7 PWM; SetPinChannel 7 1
backlog SetPinRole 8 PWM; SetPinChannel 8 2
backlog SetPinRole 9 PWM; SetPinChannel 9 3
backlog SetPinRole 24 PWM; SetPinChannel 24 4
backlog SetPinRole 26 PWM; SetPinChannel 26 5
SetFlag 4 1
```

BP5758D:

```text
ClearIO
backlog SetPinRole 7 BP5758D_DAT; SetPinChannel 7 1
backlog SetPinRole 8 BP5758D_CLK; SetPinChannel 8 1
startDriver BP5758D
BP5758D_Map 0 1 2 3 4
SetFlag 4 1
```

Los pines y mapas son ejemplos. El mapa final sale de fotos, continuidad y
prueba de canales.

## Recomendacion para esta lampara

Hasta abrir o identificar por red:

1. Intentar control stock con TinyTuya para obtener DPS reales.
2. Si el modulo resulta BK7231N/BK7231T, hacer backup UART y probar OpenBeken.
3. Cuando los pines esten mapeados, decidir si migrar a ESPHome/LibreTiny.
4. Si el modulo resulta ESP8266/ESP8285, elegir Tasmota si queres MQTT simple o
   ESPHome si queres gestion desde Home Assistant.

## Fuentes

- Tasmota Templates: https://tasmota.github.io/docs/Templates/
- ESPHome LibreTiny: https://esphome.io/components/libretiny/
- ESPHome LibreTiny PWM: https://esphome.io/components/output/libretiny_pwm.html
- OpenBeken repository: https://github.com/codekow/OpenBeken
- OpenBeken Pin Roles: https://github-wiki-see.page/m/openshwprojects/OpenBK7231T_App/wiki/Pin-Roles
- LibreTiny CBU board: https://docs.libretiny.eu/boards/cbu/

