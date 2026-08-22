# 04 — Diseño de `state_machine`

## Estados

| Estado | Descripción |
|---|---|
| `IDLE` | En reposo, esperando comando |
| `HOMING` | Ejecutando rutina de calibración de cero |
| `CALIBRATING` | Ejecutando auto-calibración de backlash |
| `MOVING` | Movimiento manual directo (MOVE/GOTO) |
| `SCANNING` | Lazo de autoenfoque corriendo (barrido grueso + búsqueda ternaria) |
| `FOCUSED` | Convergió, sosteniendo posición a corriente mínima (hold) |
| `ERROR` | Estado de falla, rechaza movimiento hasta `RESET` |

## Tabla de transiciones

| Estado actual | Evento | Estado siguiente |
|---|---|---|
| `IDLE` | comando `HOME` | `HOMING` |
| `IDLE` | comando `MOVE`/`GOTO` (posición ya conocida) | `MOVING` |
| `IDLE` | comando `AUTOFOCUS` (posición ya conocida) | `SCANNING` |
| `IDLE` | comando `CALIBRATE_BACKLASH` (posición ya conocida) | `CALIBRATING` |
| `HOMING` | switch detectado, doble aproximación OK | `IDLE` (posición = 0) |
| `HOMING` | timeout, switch nunca detectado | `ERROR` |
| `CALIBRATING` | rutina completa (3-5 mediciones) | `IDLE` |
| `MOVING` | movimiento completo | `IDLE` |
| `SCANNING` | convergencia (búsqueda ternaria terminó) | `FOCUSED` |
| `SCANNING` | comando `STOP` | `IDLE` |
| `SCANNING` | llega a un límite de recorrido sin converger | `ERROR` |
| `FOCUSED` | comando `AUTOFOCUS` (re-enfocar) | `SCANNING` |
| `FOCUSED` | comando `MOVE`/`GOTO` | `MOVING` |
| `ERROR` | comando `RESET` | `IDLE` (posición vuelve a "desconocida", exige re-home) |

## Guarda de precondición

`MOVE`, `GOTO`, `AUTOFOCUS` y `CALIBRATE_BACKLASH` requieren posición conocida (haber hecho `HOME` al menos una vez). Si se reciben con posición desconocida, `command_dispatcher` los rechaza directo con un error — **no** involucran al `state_machine`. Mantiene la máquina de estados simple; la validación de precondición vive en la capa de despacho de comandos, no en los estados.

## Pendiente

- Cómo `SCANNING` maneja internamente sus dos fases (barrido grueso → búsqueda ternaria) — resuelto en `05-scanning-fases.md` como una variable de fase interna, no sub-estados de primer nivel.
