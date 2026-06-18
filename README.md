# LINDA SMART A60-LED RGB Reverse Engineering

Repositorio local para investigar, documentar y liberar de la nube una lampara
inteligente `LINDA SMART A60-LED RGB` de 9 W, rosca E27, RGB+CCT.

El objetivo es controlar la lampara desde software propio, Home Assistant,
ESPHome, Tasmota u OpenBeken, priorizando control local, backups del firmware
original y seguridad electrica.

## Estado actual

| Area | Estado | Nota |
| --- | --- | --- |
| Producto | Identificado por ficha publica | A60, 9 W, E27, RGB+CCT, WiFi |
| Chipset | Pendiente de confirmar | Hipotesis fuerte: ecosistema Tuya/Beken o ESP Tuya antiguo |
| OTA | Pendiente de prueba | CloudCutter solo si es Beken/Realtek no parcheado |
| UART | Recomendado como ruta confiable | Requiere abrir la lampara y backup antes de escribir |
| API local stock | Confirmada | Tuya LAN v3.5 por TCP 6668; ver `docs/control_handoff.md` |

## Especificaciones estimadas

Segun la ficha publica de Linda Smart:

- Formato: A60, rosca E27
- Potencia: 9 W
- Flujo luminoso: hasta 810 lm
- Alimentacion: 220-240 V, 50 Hz
- Corriente indicada: 280 mA
- Color: RGB + blancos calidos/frios
- CCT: 2700 K a 6500 K
- Conectividad: WiFi
- Control: brillo, color, programacion por app

Fuente: https://linda-smart.com/producto/bombilla-smart-a60-led-rgb/

## Advertencia electrica

Esta lampara trabaja conectada a 220 V AC. Muchas lamparas WiFi economicas usan
fuentes internas no aisladas o con aislamiento minimo. Una placa abierta puede
tener partes vivas aunque el modulo WiFi sea de 3.3 V.

Reglas de trabajo:

1. Nunca conectes el USB-UART si la lampara esta alimentada por red AC.
2. Para UART, alimenta solo el modulo logico con 3.3 V desde una fuente aislada.
3. Descarga capacitores antes de tocar la placa y verifica con multimetro.
4. Usa gafas, guantes finos de trabajo, soporte estable y buena ventilacion.
5. No pruebes la lampara abierta en el portalampparas sin aislamiento.
6. Guarda el firmware original antes de borrar nada.
7. Trata los dumps como secretos: pueden contener SSID, password y claves Tuya.

## Hipotesis tecnica

La lampara parece pertenecer al ecosistema de productos white-label Tuya/Smart
Life que se vende con marca local. En lamparas A60 RGB+CCT de 2022 en adelante
son comunes:

- Beken BK7231N: modulos Tuya `CB2L`, `CB3L`, `CBU`, `CB2S`, `CB3S`.
- Beken BK7231T: modulos Tuya `WB2L`, `WB3L`, `WB2S`, `WB3S`.
- ESP8266/ESP8285: modulos Tuya antiguos `TYWE2S`, `TYWE3S`, `TYLC*`.
- Realtek RTL8710BN/RTL8720CF: menos comun, pero soportado parcialmente por
  CloudCutter y LibreTiny.
- Driver LED: cinco PWM directos o IC dedicado como `BP5758D`, `SM2135`,
  `SM2235`, `KP18058`/familia similar.

No se debe elegir firmware final hasta confirmar el modulo real.

## Flujo de proyecto

1. Inventario no destructivo: fotos, etiqueta, app, MAC, IP, puertos y trafico.
2. API local stock: obtener `device_id`, `local_key`, version Tuya y DPS.
3. Decision OTA: probar CloudCutter solo si el perfil/firmware es compatible.
4. Apertura fisica: identificar modulo, pines UART y driver LED.
5. Backup: dump completo, hash SHA-256 y notas de procedencia.
6. Flasheo: OpenBeken/ESPHome/Tasmota segun chipset.
7. Mapeo de canales: R, G, B, CW, WW por medicion.
8. Integracion local: MQTT, API nativa ESPHome o TinyTuya/localtuya.

## Estructura

```text
linda-smart-reverse-engineering/
├── README.md
├── SOURCES.md
├── dashboard/
│   ├── backend/
│   └── frontend/
├── docs/
│   ├── hardware_research.md
│   ├── flashing_guide.md
│   ├── firmware_options.md
│   ├── control_handoff.md
│   ├── local_api.md
│   └── network_analysis.md
├── scripts/
│   ├── local_control.py
│   ├── fetch_tuya_devices_by_id.py
│   ├── light_status.py
│   ├── light_dance.py
│   └── packet_sender.py
├── config/
│   ├── esphome_linda_a60_bk7231n_rgbcct_pwm.yaml
│   ├── esphome_linda_a60_esp8266_rgbcct_pwm.yaml
│   ├── openbeken_autoexec_bp5758d.example.bat
│   ├── openbeken_autoexec_pwm.example.bat
│   ├── tasmota_backlog_rgbcct_pwm.example.txt
│   └── tasmota_template_rgbcct_pwm.example.json
├── firmware/
│   └── backups/
└── captures/
    ├── photos/
    └── pcap/
```

## Primeros comandos sugeridos

```bash
cd /Users/Daniel/Documents/home_hack/linda-smart-reverse-engineering
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r dashboard/backend/requirements.txt

# Descubrimiento local Tuya
python -m tinytuya scan

# Escaneo de red cuando ya conozcas la IP
nmap -Pn -sV -p 80,443,6666,6667,6668,6669,7000,8883 LAMPARA_IP
```

## Dashboard local

El dashboard en `dashboard/` expone una UI React + Vite y un backend FastAPI
para monitorear fixtures, watcher, logs y controles manuales de lamparas.
Usa token bearer simple para LAN local; cambiar `DASHBOARD_TOKEN` en `.env`
antes de exponerlo fuera de esta Mac. El frontend valida el token con
`/api/session` antes de guardarlo y avisa si sigue activo el token de desarrollo.

Desarrollo con frontend y backend separados:

```bash
cd /Users/Daniel/Documents/home_hack/linda-smart-reverse-engineering
source .venv/bin/activate
pip install -r dashboard/backend/requirements.txt
DASHBOARD_TOKEN=local-goal-lights uvicorn dashboard.backend.app.main:app --host 0.0.0.0 --port 8787 --reload

cd dashboard/frontend
npm install
npm run dev
```

Modo empaquetado local:

```bash
cd dashboard/frontend
npm run build

cd ../..
DASHBOARD_TOKEN=local-goal-lights uvicorn dashboard.backend.app.main:app --host 0.0.0.0 --port 8787
```

Abrir `http://localhost:8787` o `http://IP_DE_LA_MAC:8787` desde la LAN.

Para desarrollo con otro origen Vite, usar `DASHBOARD_CORS_ORIGINS` con una
lista separada por comas. En modo empaquetado FastAPI sirve el frontend desde
el mismo origen, asi que no hace falta CORS. Las respuestas del dashboard usan
rutas relativas y redactan token, `devices.json`, `.env`, claves Tuya locales y
IDs completos de dispositivos antes de llegar al browser.

Ver `dashboard/RUNBOOK.md` para el checklist de LAN, pruebas automatizadas,
smoke test empaquetado y regresion de los comandos CLI existentes.

## Decision rapida por chipset

| Chip confirmado | Firmware recomendado | Ruta mas segura |
| --- | --- | --- |
| ESP8266/ESP8285 | Tasmota o ESPHome | UART con `esptool.py` |
| BK7231N/BK7231T | OpenBeken o ESPHome/LibreTiny | Backup UART con `ltchiptool`; OTA solo si CloudCutter aplica |
| RTL8720CF/RTL8710BN | OpenBeken/LibreTiny si soportado | Ver docs de LibreTiny y CloudCutter |
| Desconocido o driver raro | Stock + TinyTuya/localtuya | API local hasta tener fotos y dump |

## Convencion de bitacora

- Fotos internas: `captures/photos/YYYY-MM-DD_*.jpg`
- PCAP: `captures/pcap/YYYY-MM-DD_pairing_*.pcapng`
- Backups: `firmware/backups/linda-a60-CHIP-FLASHSIZE-DATE.bin`
- Hashes: guardar al lado como `.sha256`
- Notas: actualizar los documentos de `docs/` con cada hallazgo real
