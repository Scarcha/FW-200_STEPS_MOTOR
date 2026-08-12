# Firmware — Sistema de Autoenfoque Motorizado

Firmware para el control de movimiento del subsistema de autoenfoque (STM32 Nucleo, fase de banco de pruebas). Ver `docs/` para el diseño detallado antes de tocar código.

## Estado del proyecto

🟡 **Fase de diseño** — la arquitectura y la lógica de `motion_profile` están definidas (ver `docs/`), todavía no hay implementación.

## Estructura

```
app/       ← lógica portable (sin dependencias de hardware)
hal_bsp/   ← capa de hardware, específica de STM32 (se reemplaza al migrar a Raspberry Pi)
test/      ← tests de la lógica pura, corren en PC sin hardware
docs/      ← decisiones de diseño
```

## Hardware objetivo (fase actual)

- STM32 Nucleo
- Driver A4988 + motor NEMA17 (200 pasos/vuelta)
- Husillo T8 + tuerca antibacklash, avance 8mm/vuelta
- Microswitch de home
- Microstepping: 1/16

## Documentación de diseño

1. [`docs/01-arquitectura.md`](docs/01-arquitectura.md) — capas del firmware, qué se porta y qué no
2. [`docs/02-motion-profile.md`](docs/02-motion-profile.md) — interfaces, constantes, homing
3. [`docs/03-calibracion-backlash.md`](docs/03-calibracion-backlash.md) — auto-calibración empírica
