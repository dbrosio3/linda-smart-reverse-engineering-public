# Control local por API sin flashear

Este documento cubre la Fase 4: controlar la lampara con firmware original,
sin abrirla ni escribir firmware. La hipotesis es que usa protocolo Tuya LAN.

Para retomar rapidamente en otra conversacion, usar primero
`docs/control_handoff.md`.

## Modelo mental

Un dispositivo Tuya WiFi tiene:

- `device_id`: identificador unico del dispositivo emparejado.
- `local_key`: clave simetrica usada para cifrar trafico local.
- `protocol_version`: normalmente 3.1, 3.3, 3.4 o 3.5.
- `dps`: datapoints que representan estado y comandos.

La app oficial puede seguir usando nube. TinyTuya/localtuya hablan directo por
LAN, normalmente por TCP 6668 y discovery UDP 6666/6667/7000.

## Obtener device_id y local_key

Metodo recomendado:

1. Emparejar la lampara con Smart Life, Tuya Smart o la app del fabricante.
2. Crear proyecto en Tuya IoT Platform.
3. Asociar la cuenta de la app al proyecto.
4. Usar `python -m tinytuya wizard`.

Comandos:

```bash
cd /Users/Daniel/Documents/home_hack/linda-smart-reverse-engineering
python3 -m venv .venv
source .venv/bin/activate
pip install tinytuya

python -m tinytuya scan
python -m tinytuya wizard
```

El wizard crea:

```text
devices.json
tuya-raw.json
snapshot.json
```

No subir esos archivos a repos publicos. Contienen claves.

Notas:

- Si reseteas o re-emparejas la lampara, la `local_key` cambia.
- Smart Life y Tuya Smart no siempre comparten datos; hay que asociar la cuenta
  correcta al proyecto.
- Si la app del fabricante es white-label Tuya, puede requerir elegir el app
  schema correcto o usar Smart Life para el emparejamiento.

### Workaround si Tuya deniega listar la cuenta

En la prueba 2026-05-23, Tuya Cloud permitio consultar una lampara por Device
ID, pero denego el endpoint que TinyTuya usa para listar todos los dispositivos
del usuario:

```text
GET /v1.0/devices/{device_id} -> success
GET /v1.0/users/{uid}/devices -> code 1106 permission deny
```

En ese caso, `python -m tinytuya wizard` falla aunque el `device_id`, region,
API key y API secret sean correctos. Usar el helper local para consultar cada
Device ID conocido y crear `devices.json`:

```bash
python scripts/fetch_tuya_devices_by_id.py --region us \
  DEVICE_ID_1 \
  DEVICE_ID_2 \
  DEVICE_ID_3
```

El script usa `tinytuya.json` para credenciales, `snapshot.json` para completar
IP/version LAN y escribe `devices.json` compatible con los scripts locales. Los
tres archivos contienen secretos y estan ignorados por git.

## Descubrir version y DPS

```bash
python -m tinytuya scan
python scripts/local_control.py --from-devices-json devices.json status
python scripts/local_control.py --from-devices-json devices.json dps
```

Ejemplo de DPS frecuentes en luces Tuya nuevas:

| DP | Nombre comun | Tipo esperado |
| --- | --- | --- |
| 20 | switch_led | boolean |
| 21 | work_mode | `white`, `colour`, `scene`, `music` |
| 22 | bright_value_v2 | entero 10-1000 |
| 23 | temp_value_v2 | entero 0-1000 |
| 24 | colour_data_v2 | HSV serializado |
| 25 | scene_data_v2 | string |

En firmwares viejos puede aparecer otra numeracion, por ejemplo DP 1/2/3/4/5.
No asumir: leer `status()` y probar de a un comando.

## Uso de scripts incluidos

Variables de entorno:

```bash
export TUYA_DEVICE_ID="DEVICE_ID"
export TUYA_LOCAL_KEY="LOCAL_KEY"
export TUYA_DEVICE_IP="LAMP_IP"
export TUYA_VERSION="3.3"
```

Estado:

```bash
python scripts/local_control.py status
```

Estado semantico de todas las lamparas:

```bash
python scripts/light_status.py --from-devices-json devices.json
python scripts/light_status.py --from-devices-json devices.json --json --include-raw
```

El resumen lee el estado actual por LAN y decodifica `colour_data_v2` como
HSV: `hue`, `saturation` y `value`. En modo `colour`, `brightness` es ese
`value`; en modo `white`, `brightness` sale de `bright_value_v2`. Para recrear
exactamente el estado visible tambien importan `work_mode`, `saturation` y, si
esta en blanco, `temp_value_v2`.

Encender/apagar:

```bash
python scripts/local_control.py on
python scripts/local_control.py off
```

Color RGB:

```bash
python scripts/local_control.py rgb 255 0 0
python scripts/local_control.py rgb 0 255 0
python scripts/local_control.py rgb 0 0 255
```

Blanco CCT:

```bash
python scripts/local_control.py white --brightness 1000 --temperature 10
python scripts/local_control.py white --brightness 1000 --temperature 500
python scripts/local_control.py white --brightness 1000 --temperature 1000
```

Enviar DP especifico:

```bash
python scripts/packet_sender.py --dp 20 --value true
python scripts/packet_sender.py --dp 21 --value '"white"'
python scripts/packet_sender.py --dp 22 --value 500
```

`packet_sender.py` no implementa cifrado Tuya a mano; usa TinyTuya para no
duplicar protocolo ni cometer errores criptograficos.

## Home Assistant sin flashear

Opciones:

- `tuya-local` de make-all: integracion local con configuraciones por tipo de
  dispositivo.
- `localtuya`: integracion local que requiere IP, device_id, local_key y DPS.
- TinyTuya en scripts propios, automations o servicios externos.

Precauciones:

- Muchos dispositivos Tuya aceptan pocas conexiones locales simultaneas.
- Cerrar la app movil si localtuya/TinyTuya no responde.
- Bloquear salida a internet mejora privacidad, pero puede romper funciones de
  la app y actualizaciones. Probar despues de tener local control estable.

Regla de firewall sugerida:

```text
Permitir: LAN -> LAMPARA_IP TCP 6668, UDP 6666/6667/7000
Bloquear: LAMPARA_IP -> WAN
Opcional: permitir NTP local si lo necesitas
```

## Troubleshooting

| Error | Causa probable | Solucion |
| --- | --- | --- |
| `Failed to authenticate` | local_key vieja o version incorrecta | Repetir wizard; probar 3.3/3.4/3.5 |
| No aparecen DPS | Otra conexion ocupando el socket | Cerrar app/integraciones y reintentar |
| TinyTuya scan no ve nada | VLAN/firewall bloquea UDP | Ejecutar desde misma subred |
| `Unable to get device list` con `GET /devices/{id}` exitoso en debug | Tuya permite consultar por Device ID pero deniega listar el usuario | Usar `scripts/fetch_tuya_devices_by_id.py` |
| `code 28841107` data center suspended | Data center no habilitado para el proyecto/API | Habilitar ese data center o usar la region que permite vincular Smart Life |
| Comando RGB no hace nada | DPS distinto o modo incorrecto | Cambiar a `colour`, leer status, usar DP raw |
| Tras reset no conecta | local_key cambio | Re-emparejar y repetir wizard |

## Fuentes

- TinyTuya README: https://github.com/jasonacox/tinytuya
- Tuya local key support article: https://support.tuya.com/en/help/_detail/Kf9vpx3t5qgpl
- tuya-local Home Assistant: https://github.com/make-all/tuya-local
- localtuya Home Assistant: https://github.com/mbolty/localtuya
