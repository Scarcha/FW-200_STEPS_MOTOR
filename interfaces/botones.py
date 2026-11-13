"""Seis botones a GND con pull-up interno. Cada flanco se publica como evento."""
from gpiozero import Button


class Botones:
    def __init__(self, cfg_gpio: dict, publicar):
        self._botones = []
        self._alejar = self._crear(cfg_gpio["alejar"], publicar, "ALEJAR")
        self._acercar = self._crear(cfg_gpio["acercar"], publicar, "ACERCAR")
        for n, pin in enumerate(cfg_gpio["segmentos"], start=1):
            b = Button(pin, pull_up=True, bounce_time=0.05)
            b.when_pressed = lambda n=n: publicar("SEGMENTO", n)
            self._botones.append(b)

    def _crear(self, pin, publicar, nombre):
        b = Button(pin, pull_up=True, bounce_time=0.03)
        b.when_pressed = lambda: publicar(nombre + "_ON")
        b.when_released = lambda: publicar(nombre + "_OFF")
        self._botones.append(b)
        return b

    @property
    def ambos_direccion(self) -> bool:
        return self._alejar.is_pressed and self._acercar.is_pressed

    def close(self):
        for b in self._botones:
            b.close()
