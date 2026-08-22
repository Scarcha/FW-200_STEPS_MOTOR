# 01 — Arquitectura de firmware

## Plataforma

**Raspberry Pi 5**, corriendo Raspberry Pi OS (Linux). Todo el sistema — control de motor, cámara y cálculo de focus score — vive en un solo proceso Python en una sola máquina.

**Librería GPIO: gpiozero**, con backend `lgpio`. Es la recomendación oficial de Raspberry Pi Foundation para la Pi 5 (el chip RP1 que maneja el GPIO no es compatible con RPi.GPIO ni pigpio).

## Principio de diseño

Separar la lógica de control (independiente de cómo se generan las señales eléctricas) de la capa que efectivamente mueve pines GPIO. Permite testear la lógica de `app/` en cualquier máquina, sin hardware conectado.

## Capas

### `app/` — lógica de control

| Módulo | Responsabilidad |
|---|---|
| `state_machine` | Estados: IDLE → HOMING → SCANNING → FOCUSED → ERROR |
| `command_dispatcher` | Recibe comandos (HOME, MOVE, GOTO, STATUS, STOP) y los despacha al estado correspondiente |
| `motion_profile` | Traduce mm ↔ pasos, homing, compensación de backlash |
| `calibration` | Rutina de auto-calibración de backlash (ver doc 03) |
| `autofocus_algorithm` | Barrido grueso + búsqueda ternaria/áurea |

### `hal_bsp/` — capa de hardware (GPIO de la Pi 5)

| Módulo | Responsabilidad |
|---|---|
| `stepper_driver` | Pines STEP/DIR/ENABLE del A4988, vía gpiozero (`DigitalOutputDevice`/`PWMOutputDevice`) |
| `home_sensor` | Lectura del microswitch vía gpiozero `Button`, pull-up interno |
| `calibration_store` | Persistencia del backlash medido y límites de home en un archivo local (JSON o SQLite) |

### `test/`

Tests de la lógica pura (`motion_profile`, `command_dispatcher`, `state_machine`), corren sin GPIO real — mockeando `hal_bsp/`.

## Decisión: dónde vive el timing de pulsos

`stepper_driver` controla la cadencia de pulsos internamente. `motion_profile` solo pide "N pasos, en tal dirección" — no gestiona timing.

La Pi 5 no tiene un timer de hardware dedicado a esto (a diferencia de un microcontrolador), así que la cadencia se genera por software y tiene algo de jitter — variación de unos pocos microsegundos entre pulsos, porque el kernel de Linux puede interrumpir el proceso en cualquier momento. Se acepta este trade-off porque el sistema no usa rampas y opera siempre a velocidad baja (ver doc 02) — en ese régimen, el jitter no genera pasos perdidos.

## Decisión: sin rampas de aceleración

Cadencia de pulsos fija. El sistema opera siempre a velocidad baja (por diseño, favorece precisión y bajo consumo), así que no hace falta perfil de aceleración/desaceleración.

## Pendiente

- Asignación de pines GPIO (BCM) para STEP/DIR/ENABLE del A4988 y el microswitch.
- Validar experimentalmente que el jitter de gpiozero/lgpio a la cadencia elegida no genera pasos perdidos.
