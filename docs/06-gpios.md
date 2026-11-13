# 06 - Asignación de GPIOs

## Decisión: Se evita el uso de GPIOs asociados a interfaces de comunicación

| Nombre del Pin | GPIO | Pin Físico |
|---|---|---|
| `STEP` | GPIO17 | 11 |
| `DIR` | GPIO27 | 13 |
| `ENABLE` | GPIO22 | 15 |
| `HOME` | GPIO23 | 16 |
| `GND` | - | 14 |
| Botón alejar del home | GPIO5 | 29 |
| Botón acercar al home | GPIO6 | 31 |
| Botón segmento 1 | GPIO13 | 33 |
| Botón segmento 2 | GPIO19 | 35 |
| Botón segmento 3 | GPIO26 | 37 |
| Botón segmento 4 | GPIO16 | 36 |
| LED de la tapa | GPIO12 | 32 |
| `GND` botones | - | 30, 34, 39 |

* HOME va asociado al microswitch para detectar el final de carro
* Los botones van entre el GPIO y GND, con el pull-up interno
* La salida de LED controla la etapa que enciende los LED: [COMPLETAR]
* I²C del AS7265x: GPIO2 (SDA, pin 3) y GPIO3 (SCL, pin 5)
