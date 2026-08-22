# 05 — Fases internas de `SCANNING`

## Decisión: sub-estados internos, no estados de primer nivel

`SCANNING` sigue siendo un único estado en la tabla de `state_machine`. Adentro, maneja una variable de fase (`COARSE` | `FINE`), no dos estados separados en la máquina principal.

**Por qué:** las transiciones de guarda que ya definimos (`STOP` → `IDLE`, límite sin converger → `ERROR`) aplican igual en ambas fases. Si fueran estados de primer nivel, habría que duplicar esas mismas transiciones para cada uno. Mantenerlo como una fase interna evita esa duplicación y deja la tabla de transiciones principal como está.

## Estructura del contexto de escaneo

- `scan_phase` — COARSE | FINE

**Fase COARSE:**
- `coarse_step_mm` — tamaño de paso del barrido grueso
- `coarse_direction` — dirección actual de barrido
- `coarse_current_position`
- `coarse_best_position` — mejor score visto hasta ahora
- `coarse_best_score`

**Fase FINE (búsqueda ternaria):**
- `fine_lo`, `fine_hi` — límites del intervalo actual
- `fine_m1`, `fine_m2` — puntos internos evaluados
- `fine_score_m1`, `fine_score_m2`
- `fine_iteration_count`

## Lógica de la fase COARSE

1. Mover `coarse_step_mm` en `coarse_direction`
2. Capturar → calcular score
3. Si score > `coarse_best_score`: actualizar `coarse_best_position`/`coarse_best_score`, seguir en la misma dirección. Si el score empezó a bajar (veníamos subiendo y ahora baja): se pasó el pico → fin de fase COARSE
4. Si se llega a un límite de recorrido sin encontrar un pico claro: transición a `ERROR` (ver `04-state-machine.md`)

Al detectar el pico (paso 3, caso "empezó a bajar"): se define el intervalo inicial de la fase FINE como `[coarse_best_position - coarse_step_mm, coarse_best_position + coarse_step_mm]`, y `scan_phase` pasa a `FINE`.

## Lógica de la fase FINE (búsqueda ternaria)

1. Calcular `m1`, `m2` dentro de `[fine_lo, fine_hi]` (proporción 1/3 y 2/3)
2. Mover a `m1` → capturar → score → `fine_score_m1`
3. Mover a `m2` → capturar → score → `fine_score_m2`
4. Comparar: si `fine_score_m1 > fine_score_m2` → descartar `[m2, fine_hi]`, `fine_hi = m2`. Si no → descartar `[fine_lo, m1]`, `fine_lo = m1`
5. Si `(fine_hi - fine_lo) < UMBRAL_CONVERGENCIA_MM`: `SCANNING` transiciona a `FOCUSED` (posición final = punto medio del intervalo). Si no: repetir desde el paso 1 con el intervalo reducido

## Pendiente

- Valor de `UMBRAL_CONVERGENCIA_MM` — debería estar atado a la resolución real del mecanismo (2.5 µm/paso) y a la profundidad de campo del objetivo (4-9 µm), no a un número arbitrario. Definir cuando tengamos el mecanismo armado para medir ruido real del focus score.
- Criterio exacto de "empezó a bajar" en la fase COARSE — ¿comparar contra el punto anterior directo, o promediar los últimos N puntos para tolerar ruido? Sin decidir.
