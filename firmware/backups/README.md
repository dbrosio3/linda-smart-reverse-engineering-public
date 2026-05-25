# Firmware backups

Guardar aqui dumps originales de la lampara.

Reglas:

- Hacer backup antes de borrar o escribir firmware.
- Guardar hash SHA-256 al lado del binario.
- No publicar dumps sin limpiarlos o sin asumir que pueden contener SSID,
  password, tokens y claves Tuya.
- Preferir dumps de una lampara emparejada a un SSID dummy si se va a pedir
  soporte en foros/proyectos.

Ejemplo:

```bash
shasum -a 256 linda-a60-bk7231n-2m-2026-05-23_1300.bin \
  > linda-a60-bk7231n-2m-2026-05-23_1300.bin.sha256
```

