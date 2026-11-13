# Firmware — Sistema de Autoenfoque Motorizado

Firmware para el control de movimiento del subsistema de autoenfoque. Ver `docs/` para el diseño detallado antes de tocar código.

## Estado del proyecto

🟡 **Fase de diseño** — la arquitectura y la lógica de `motion_profile` están definidas (ver `docs/`), todavía no hay implementación.

## Estructura

```
app/       ← lógica de control (sin dependencias de GPIO directo)
hal_bsp/   ← capa de hardware, GPIO de la Raspberry Pi 5 (gpiozero + lgpio)
test/      ← tests de la lógica pura, corren sin hardware real
docs/      ← decisiones de diseño
```

## Hardware objetivo

- Raspberry Pi 5
- Driver A4988 + motor NEMA17 (200 pasos/vuelta)
- Husillo T8 + tuerca antibacklash, avance 8mm/vuelta
- Microswitch de home
- Microstepping: 1/16
- Lenguaje: Python — librería GPIO: gpiozero (backend lgpio)

## Documentación de diseño

1. [`docs/01-arquitectura.md`](docs/01-arquitectura.md) — plataforma, capas del firmware
2. [`docs/02-motion-profile.md`](docs/02-motion-profile.md) — interfaces, constantes, homing
3. [`docs/03-calibracion-backlash.md`](docs/03-calibracion-backlash.md) — auto-calibración empírica
4. [`docs/04-state-machine.md`](docs/04-state-machine.md) — estados y transiciones
5. [`docs/05-scanning-fases.md`](docs/05-scanning-fases.md) — fases internas del autoenfoque
6. [`docs/06-gpios.md`](docs/06-gpios.md) — asignación de pines
7. [`docs/07-A4988.md`](docs/07-A4988.md) — conexión del driver
8. [`docs/08-firmware-servicio.md`](docs/08-firmware-servicio.md) — firmware de servicio (`folarad.py`)
