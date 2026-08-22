# 03 — Auto-calibración de backlash

## Por qué es empírica y no una constante fija

El backlash real depende del ensamble físico (juego del acople, ajuste de la tuerca antibacklash, flexión de piezas impresas) — no es un número de datasheet. Medirlo con el propio sistema, usando el microswitch como referencia absoluta, es más confiable que estimarlo a mano.

## Rutina

```
1. Homing normal → posición conocida = 0
2. Mover N pasos hacia ADELANTE (alejándose del switch), guardar N
3. Mover N pasos hacia ATRÁS (misma cantidad, buscando volver a 0)
4. Re-detectar el microswitch:
   - Si se activa exactamente en el paso N esperado → backlash ≈ 0
   - Si el motor necesitó pasos EXTRA para volver a activar el switch
     → esos pasos extra = backlash medido
5. Guardar como BACKLASH_COMPENSATION_MM
6. Repetir 3-5 veces, promediar (reduce ruido de una sola medición)
```

## Dónde se guarda

`hal_bsp/calibration_store` — persistencia en un archivo local (JSON o SQLite) en el filesystem de la Raspberry Pi, para no recalibrar en cada arranque.

## Pendiente de decidir

Disparo de la calibración:

| Opción | Ventaja | Costo |
|---|---|---|
| Manual (comando `CALIBRATE_BACKLASH`) | Rápido, no agrega tiempo al arranque normal | Puede quedar desactualizado si el mecanismo se desgasta |
| Automática en cada `motion_home()` | Siempre con valor fresco | Agrega tiempo a cada arranque |

Sin resolver todavía — evaluar una vez que tengamos el mecanismo armado y sepamos cuánto tarda la rutina en la práctica.
