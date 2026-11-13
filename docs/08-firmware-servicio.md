# 08 — Firmware de servicio (`folarad.py`)

## Qué hace

1. Al encender: enciende los LED, abre la cámara con vista previa en el monitor y hace **homing una vez**.
2. Tras el homing, el carro va a `posicion_inicial_mm`.
3. Mientras se mantiene un botón de dirección, el carro se mueve; al soltarlo, se detiene.
4. Cada botón de segmento (1–4) registra una medición: la guarda en `registros.csv` y la envía a la API.
5. La cámara transmite en vivo todo el tiempo, con una franja de estado encima.

## Componentes obligatorios y opcionales

| Componente | Si falla al arrancar |
|---|---|
| LED (GPIO) | El proceso termina con código 1; systemd lo reintenta cada 5 s |
| Driver del motor y home (GPIO) | Igual |
| Cámara | Igual |
| Homing | Estado ERROR en pantalla; mantener ambos botones de dirección reintenta |
| AS7265x | Sigue funcionando; el CSV queda sin espectro |

## Estados

```
HOMING ──ok──▶ LISTO
   │              ▲
 falla            │ ambos botones de dirección
   ▼              │
 ERROR ───────────┘
```

| Estado | Botones de dirección | Botones de segmento |
|---|---|---|
| HOMING | sin efecto | sin efecto |
| LISTO | jog mientras se mantienen | registran |
| ERROR | ambos a la vez: reintentar homing | sin efecto |

## Movimiento

- **Posición:** se lleva contando los pasos que el driver dio, así no depende de la velocidad real.
- **Velocidad del jog:** `velocidad_jog_mm_s` mientras se mantiene el botón. Pasados `segundos_hasta_rapida`, sube a `velocidad_jog_rapida_mm_s`.
- **Límites:** el microswitch del lado del home; al tocarlo, la posición vuelve a 0. Del otro lado, `recorrido_max_mm`.
- **Holgura:** al invertir el sentido, los primeros `holgura_mm` no se cuentan como avance.
- **Homing:** primera aproximación rápida, retroceso de `retroceso_homing_mm`, segunda aproximación lenta. El cero queda donde el microswitch se activa en la aproximación lenta.

## Envío a la API

- **Cuerpo:** `IdDispositivo`, `IdentificadorDispositivo`, `FechaHoraMedicion` (UTC, ISO 8601 con `Z`) y `TipoSegmentoMedicion` (1–4).
- **Firma:** `HMAC-SHA256(HMAC_SECRET, X-Timestamp + "." + cuerpo)`, en hexadecimal, en el encabezado `X-Signature`.
- **Cola:** `pendientes.jsonl`. Cada medición sale de la cola solo con respuesta 2xx. Sin red, se reintenta con espera creciente, entre `reintento_min_s` y `reintento_max_s`.
- **Rechazos:** una respuesta 4xx (salvo 408 y 429) pasa la medición a `rechazados.jsonl`.
- **Secretos:** `MEASUREMENTS_API_URL` y `HMAC_SECRET` van en `.env`, que está fuera de git y tiene permisos 600.

## Hilos

| Hilo | Responsable de |
|---|---|
| principal | cola de eventos, máquina de estados, franja de estado (5 Hz) |
| `carro` | único dueño del StepperDriver; homing y jog en tramos de 20 ms |
| `envio` | cola en disco y POST a la API |
| `registro` | uno por botón de segmento: lectura del AS7265x y CSV |
| gpiozero | callbacks de botones → eventos |
| Picamera2 | vista previa (QTGL con escritorio) |

## Archivos

| Archivo | Contenido |
|---|---|
| `folarad.py` | arranque, señales, cierre ordenado |
| `config.toml` | parámetros (pines, velocidades, cámara, API) |
| `app/supervisor.py` | estados y manejo de eventos |
| `app/carro.py` | homing, jog, posición |
| `app/registro.py` | registro por segmento |
| `app/envio.py` | cola y firma HMAC |
| `app/espectro.py` | AS7265x opcional |
| `interfaces/botones.py` | 6 botones |
| `interfaces/pantalla.py` | franja de estado |
| `hal_bsp/led_driver.py` | salida de LED |
| `systemd/folara.service` | servicio de usuario |

## Datos en la Pi (`~/folara_datos`)

- `registros.csv`: fecha UTC, segmento, posición y los 18 canales.
- `pendientes.jsonl`: mediciones por enviar.
- `rechazados.jsonl`: mediciones que la API rechazó.

## Instalación

```bash
cd ~/FW-200_STEPS_MOTOR
cp .env.example .env && nano .env && chmod 600 .env
python3 folarad.py                  # primero a mano, desde una terminal del escritorio
mkdir -p ~/.config/systemd/user
cp systemd/folara.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now folara
journalctl --user -u folara -f      # log
systemctl --user stop folara        # detener (apaga LED y motor)
```

## Por verificar en la Pi

- Que la ventana de video abra desde el servicio (variables `WAYLAND_DISPLAY` y `DISPLAY` del servicio).
- Formato exacto de `X-Timestamp` y de la firma frente a la API.
- `holgura_mm` con la tuerca nueva.
