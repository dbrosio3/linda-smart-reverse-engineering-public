# Analisis de red

Bitacora para capturas no destructivas. Completar con datos reales de la
lampara.

## Checklist de captura

```bash
cd /Users/Daniel/Documents/home_hack/linda-smart-reverse-engineering
mkdir -p captures/pcap

# Antes de emparejar
date | tee captures/pcap/session-start.txt
ifconfig | tee captures/pcap/ifconfig.txt
arp -a | tee captures/pcap/arp-before.txt

# Captura de pairing
sudo tcpdump -i en0 -w captures/pcap/linda-a60-pairing.pcapng \
  'udp port 6666 or udp port 6667 or udp port 7000 or tcp port 6668 or tcp port 8883 or tcp port 443 or port 53'

# Despues de emparejar
arp -a | tee captures/pcap/arp-after.txt
nmap -Pn -sV -p 80,443,6666,6667,6668,6669,7000,8883 LAMPARA_IP \
  | tee captures/pcap/nmap-linda-a60.txt
python -m tinytuya scan | tee captures/pcap/tinytuya-scan.txt
```

## Filtros Wireshark

```text
udp.port == 6666 || udp.port == 6667 || udp.port == 7000
tcp.port == 6668
tcp.port == 8883 || tcp.port == 443
dns.qry.name contains "tuya"
```

## Datos reales

| Campo | Valor |
| --- | --- |
| Fecha | 2026-05-23 |
| SSID de pruebas | Red domestica existente |
| IP lampara | Consultar `devices.json` local ignorado por git |
| MAC lampara | Confirmada al menos una desde app; no registrar completa en repo publico |
| OUI | 38:a5:c9 |
| App usada | Smart Life |
| Version protocolo Tuya | 3.5 |
| Firmware Main Module | TODO |
| Puertos abiertos | TCP 6668 en las tres lamparas |
| Device ID | TODO_NO_PUBLICAR |
| Local Key | TODO_NO_PUBLICAR |

## Hallazgos 2026-05-23

- `python -m tinytuya scan` detecto tres dispositivos Tuya LAN v3.5.
- Los tres dispositivos comparten el mismo `Product ID` de broadcast:
  `key8u54q9dtru5jw`.
- `nmap` confirmo TCP 6668 abierto en las tres IPs. Los demas puertos
  probados aparecieron como `filtered`.
- La app Smart Life muestra el `Virtual ID`, que coincide con el Device ID que
  TinyTuya detecta por LAN.
- Tuya Cloud devolvio `product_id` `b4h69dnofcbtywfa` y producto
  `Linda Smart Lampara Smart A60` para una lampara consultada por Device ID.
- El chipset fisico sigue pendiente: la red confirma ecosistema Tuya, pero no
  distingue BK7231N, BK7231T, ESP8266/ESP8285 o Realtek.

## DPS observados

Estado local exitoso via TCP 6668 y protocolo 3.5:

| DP | Valor observado | Interpretacion probable |
| --- | --- | --- |
| 20 | `false` | `switch_led` |
| 21 | `colour` | `work_mode` |
| 22 | 90, 120, 1000 | `bright_value_v2` |
| 23 | 0, 1000 | `temp_value_v2` |
| 24 | hex HSV, por ejemplo `012f01b80322` | `colour_data_v2` |
| 25 | `000e0d0000000000000000c80000` | `scene_data_v2` |
| 26 | 0 | `countdown_1` |

## Hallazgos esperados

- Si TinyTuya ve la lampara, la ruta API local es viable.
- Si hay TCP 6668, probablemente usa protocolo local Tuya 3.x.
- Si el dispositivo crea AP `SmartLife-*` en modo pairing, CloudCutter puede
  detectar el flujo si chipset/firmware son compatibles.
- Si no hay puertos locales y la app solo usa nube, revisar si la lampara esta
  en otra VLAN o si hay aislamiento cliente-cliente.
