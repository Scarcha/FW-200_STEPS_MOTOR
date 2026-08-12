# 02 — Diseño de `motion_profile`

## Interfaz de `stepper_driver` (hal_bsp)

```
stepper_driver_init()
stepper_driver_set_direction(dir)
stepper_driver_step(n_pulsos)        # cadencia fija, sin rampas
stepper_driver_enable()
stepper_driver_set_hold_current()    # corriente de retención mínima
stepper_driver_disable()
```

## Interfaz de `motion_profile` (app)

```
motion_init()                # posición interna = desconocida
motion_home()                # ver rutina abajo
motion_move_to(mm)           # absoluto, con compensación de backlash
motion_move_relative(mm)     # relativo a la posición actual
motion_get_position()        # devuelve posición conocida
motion_hold()                # baja a corriente de retención
```

## Constantes confirmadas

```
MOTOR_PASOS_POR_VUELTA = 200        # motor comprado
MICROSTEPPING          = 16          # A4988
HUSILLO_AVANCE_MM      = 8           # T8, avance por vuelta

PASOS_POR_MM = (200 × 16) / 8 = 400 pasos/mm
RESOLUCION   = 1 / 400 mm = 2.5 µm/paso
```

## Rutina de homing

```
1. Si el microswitch YA está presionado al arrancar → retroceder unos mm primero
2. Mover lento hacia el microswitch, chequeando su estado
3. Al activarse → detener inmediatamente
4. Retroceder una distancia fija pequeña (ej. 0.5mm) para salir del switch
5. Reaproximar MUY lento una segunda vez, hasta reactivar el switch
   → este segundo punto es el que se fija como posición 0
   (da un cero más repetible que la primera detección, que depende
   de a qué velocidad se venía)
6. motion_position = 0
```

## Compensación de backlash

Dirección de referencia fija: **siempre aproximar el punto final desde "hacia arriba"**.

```
motion_move_to(target_mm):
  si el movimiento final termina en dirección "hacia abajo":
      pasarse de largo unos mm más allá de target_mm
      volver a target_mm aproximando siempre "hacia arriba"
  si no:
      mover directo a target_mm
```

`BACKLASH_COMPENSATION_MM` — **no es una constante fija**, se mide empíricamente. Ver `03-calibracion-backlash.md`.

## Pendiente

- ¿La calibración de backlash se dispara manualmente (comando `CALIBRATE_BACKLASH`) o automáticamente en cada `motion_home()`? — sin decidir todavía.
- Confirmar `HUSILLO_AVANCE_MM` contra la pieza física comprada (asumido 8mm, estándar Tr8x8).
