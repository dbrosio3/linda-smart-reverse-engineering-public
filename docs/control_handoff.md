# Handoff para control local de lamparas

Este documento resume el estado util para continuar en una conversacion nueva
sin releer todo el historial. No contiene `local_key`, API secret ni Device ID
completos.

## Estado confirmado

- Hay tres lamparas `LINDA SMART A60-LED RGB` activas en la LAN domestica.
- Las tres responden al protocolo local Tuya por TCP `6668`.
- TinyTuya detecta protocolo `3.5`.
- El control local con `devices.json` funciona sin llamadas a la nube.
- `DP 20` esta confirmado como power: `true`/`false`.
- `status`, `on` y `off` fueron probados correctamente en las tres lamparas.
- El chipset fisico sigue pendiente: la red no permite distinguir con certeza
  BK7231N, BK7231T, ESP8266/ESP8285 o Realtek.

IPs LAN observadas:

```text
Consultar `devices.json` local ignorado por git.
```

Estas IPs dependen de DHCP. Conviene reservarlas en el router antes de construir
integraciones permanentes. No registrarlas completas en archivos versionados.

## Archivos importantes

Archivos seguros para referenciar:

```text
docs/control_handoff.md
docs/local_api.md
docs/network_analysis.md
scripts/local_control.py
scripts/fetch_tuya_devices_by_id.py
scripts/light_dance.py
```

Archivos privados locales, ignorados por git:

```text
devices.json
tinytuya.json
snapshot.json
tuya-raw.json
```

`devices.json` es el archivo clave para control local. Contiene `device_id`,
`local_key`, IP LAN y version de protocolo. No subirlo ni pegarlo en chats
publicos.

## Comandos base

Desde el repo:

```bash
cd /Users/Daniel/Documents/home_hack/linda-smart-reverse-engineering
source .venv/bin/activate
```

Leer estado de una lampara:

```bash
python scripts/local_control.py --from-devices-json devices.json --device LAMP_SELECTOR status
python scripts/light_status.py --from-devices-json devices.json
python scripts/light_status.py --from-devices-json devices.json --json --include-raw
```

Encender/apagar:

```bash
python scripts/local_control.py --from-devices-json devices.json --device LAMP_SELECTOR on
python scripts/local_control.py --from-devices-json devices.json --device LAMP_SELECTOR off
```

Baile RGB local:

```bash
python scripts/light_dance.py --from-devices-json devices.json
```

Version mas rapida:

```bash
python scripts/light_dance.py --from-devices-json devices.json --nowait --cycles 4 --delay 0.2 --stagger 0.08
```

Strobe on/off acotado:

```bash
# Simulacion sin tocar las lamparas
python scripts/strobe.py --from-devices-json devices.json --dry-run --cycles 3

# Rampa conservadora: una sola lampara, aprox 1.8 Hz
python scripts/strobe.py --from-devices-json devices.json --device LAMP_SELECTOR \
  --cycles 10 --on-seconds 0.25 --off-seconds 0.25 --stagger 0.03

# Mas rapido, todavia dentro del guardrail por defecto
python scripts/strobe.py --from-devices-json devices.json --nowait \
  --cycles 10 --on-seconds 0.12 --off-seconds 0.12 --stagger 0.03
```

Para buscar limite, probar primero una lampara y subir de a poco. El script se
niega por defecto a bajar de `0.10s` por fase o superar unas `30` ordenes/seg
totales, salvo que se use `--force-fast`. Para uso real conviene quedarse en
60-70% del maximo estable observado.

## DPS conocidos

Estado local observado via TCP `6668`:

| DP | Significado probable | Tipo/valor |
| --- | --- | --- |
| 20 | `switch_led` | boolean |
| 21 | `work_mode` | `white`, `colour`, `scene`, `music` |
| 22 | `bright_value_v2` | entero 10-1000 |
| 23 | `temp_value_v2` | entero 0-1000 |
| 24 | `colour_data_v2` | HSV hex de 12 caracteres |
| 25 | `scene_data_v2` | string hex |
| 26 | `countdown_1` | entero |

Ejemplos observados:

```json
{
  "20": false,
  "21": "colour",
  "22": 120,
  "23": 0,
  "24": "012f01b80322",
  "25": "000e0d0000000000000000c80000",
  "26": 0
}
```

Para RGB, estas lamparas usan el formato Tuya `hsv16` en DP `24`:

```text
HHHH SSSS VVVV
hue: 0-360
saturation: 0-1000
value/brightness: 10-1000
```

## Como se consiguieron las claves locales

`python -m tinytuya wizard` fallo porque Tuya Cloud permitio consultar una
lampara por Device ID, pero denego listar todos los dispositivos del usuario:

```text
GET /v1.0/devices/{device_id} -> success
GET /v1.0/users/{uid}/devices -> code 1106 permission deny
```

El workaround fue:

```bash
python scripts/fetch_tuya_devices_by_id.py --region us \
  DEVICE_ID_1 \
  DEVICE_ID_2 \
  DEVICE_ID_3
```

Ese script usa `tinytuya.json` para credenciales Tuya Cloud, consulta cada
dispositivo individualmente y escribe `devices.json`.

La region que funciono fue:

```text
Western America -> us
```

`us-e` produjo errores de data center y no era la region efectiva de la cuenta
Smart Life.

## Para integraciones futuras

Opciones razonables:

- Seguir usando `tinytuya` desde scripts propios.
- Exponer un pequeno servicio local HTTP/MQTT que use `devices.json`.
- Integrar Home Assistant con `localtuya` o `tuya-local`.
- Bloquear salida WAN de las lamparas solo despues de confirmar que el control
  local sigue funcionando y que no se necesita Smart Life remoto.

Precauciones:

- Si se resetea o re-empareja una lampara, cambia su `local_key` y hay que
  regenerar `devices.json`.
- Si cambia la IP LAN, actualizar `devices.json` o reservar DHCP.
- No correr escaneos o scripts agresivos en bucle; muchos dispositivos Tuya
  baratos toleran pocas conexiones simultaneas.
