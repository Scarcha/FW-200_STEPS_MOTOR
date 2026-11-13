from gpiozero import DigitalOutputDevice


class LedDriver:
    """LED de iluminación de la tapa, conmutados por un GPIO."""

    def __init__(self, pin: int, active_high: bool = True):
        self._salida = DigitalOutputDevice(pin, active_high=active_high, initial_value=False)

    def encender(self):
        self._salida.on()

    def apagar(self):
        self._salida.off()

    @property
    def encendido(self) -> bool:
        return bool(self._salida.value)

    def close(self):
        self._salida.off()
        self._salida.close()
