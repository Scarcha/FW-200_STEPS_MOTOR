# 01 — Arquitectura de firmware

## Principio

`app/` no conoce detalles de STM32. Al migrar de Nucleo a Raspberry Pi, solo se reescribe `hal_bsp/`; el resto se porta sin cambios.

## Capas

### `app/` — lógica portable

| Módulo | Responsabilidad |
|---|---|
| `state_machine` | Estados: IDLE → HOMING → SCANNING → FOCUSED → ERROR |
| `command_protocol` | Parser de comandos por serial (HOME, MOVE, GOTO, STATUS, STOP) |
| `motion_profile` | Traduce mm ↔ pasos, homing, compensación de backlash |
| `calibration` | Rutina de auto-calibración de backlash (ver doc 03) |
| `autofocus_algorithm` | Barrido grueso + búsqueda ternaria/áurea |

### `hal_bsp/` — capa de hardware (específica de STM32)

| Módulo | Responsabilidad |
|---|---|
| `stepper_driver` | Pines STEP/DIR/ENABLE del A4988, timer de cadencia de pulsos |
| `home_sensor` | Lectura del microswitch (GPIO) |
| `uart_transport` | Comandos por USB-serial |
| `calibration_store` | Persistencia del backlash medido y límites de home (NVS/flash) |

### `test/`

Tests de la lógica pura (`motion_profile`, `command_protocol`), corren en PC sin hardware.

## Decisión: dónde vive el timing de pulsos

`stepper_driver` controla la cadencia de pulsos internamente. `motion_profile` solo pide "N pasos, en tal dirección" — no gestiona timing.

## Decisión: sin rampas de aceleración

Cadencia de pulsos fija. El sistema opera siempre a velocidad baja (por diseño, favorece precisión y bajo consumo), así que no hace falta perfil de aceleración/desaceleración.
