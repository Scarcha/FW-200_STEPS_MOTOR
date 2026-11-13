"""AS7265x opcional: si no está, el equipo sigue funcionando sin espectro."""
import logging
import threading

log = logging.getLogger("folara.espectro")

CANALES = [
    ("A", 410), ("B", 435), ("C", 460), ("D", 485), ("E", 510), ("F", 535),
    ("G", 560), ("H", 585), ("R", 610), ("I", 645), ("S", 680), ("J", 705),
    ("T", 730), ("U", 760), ("V", 810), ("W", 860), ("K", 900), ("L", 940),
]


class Espectrometro:
    def __init__(self):
        self._sensor = None
        self._lock = threading.Lock()

    def iniciar(self) -> bool:
        try:
            from hal_bsp.AS7265x import AS7265x
            sensor = AS7265x()
            if sensor.begin():
                self._sensor = sensor
                return True
        except Exception as e:
            log.warning("AS7265x no disponible: %s", e)
        self._sensor = None
        return False

    @property
    def disponible(self) -> bool:
        return self._sensor is not None

    def leer(self):
        """Una lectura sin LED del sensor. Devuelve {nm: valor} o None."""
        if self._sensor is None:
            return None
        with self._lock:
            try:
                if not self._sensor.take_measurements():
                    return None
                datos = self._sensor.get_all_outputs()
                return {nm: datos[letra] for letra, nm in CANALES}
            except Exception as e:
                log.warning("Lectura del AS7265x falló: %s", e)
                return None
