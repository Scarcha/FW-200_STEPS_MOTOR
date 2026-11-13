"""Botón de segmento: guarda la medición localmente y la deja en cola para la API."""
import csv
import logging
import os
import threading
from datetime import datetime, timezone

from app.espectro import CANALES

log = logging.getLogger("folara.registro")


def ahora_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Registrador:
    def __init__(self, cfg_dispositivo: dict, carpeta: str, carro, espectro, enviador):
        self.id = int(cfg_dispositivo["id"])
        self.identificador = str(cfg_dispositivo["identificador"])
        self.ruta_csv = os.path.join(carpeta, "registros.csv")
        self.carro = carro
        self.espectro = espectro
        self.enviador = enviador
        self._ocupado = threading.Lock()
        self.ultimo = None  # (segmento, fecha) para la pantalla

    def registrar(self, segmento: int) -> bool:
        """Lanza el registro en otro hilo. False si ya hay uno en curso."""
        if not self._ocupado.acquire(blocking=False):
            return False
        threading.Thread(target=self._registrar, args=(segmento,), name="registro", daemon=True).start()
        return True

    def _registrar(self, segmento: int):
        try:
            fecha = ahora_utc_iso()
            posicion = self.carro.posicion_mm
            espectro = self.espectro.leer()
            self._guardar_csv(fecha, segmento, posicion, espectro)
            self.enviador.encolar({
                "IdDispositivo": self.id,
                "IdentificadorDispositivo": self.identificador,
                "FechaHoraMedicion": fecha,
                "TipoSegmentoMedicion": segmento,
            })
            self.ultimo = (segmento, fecha)
            log.info("Segmento %d registrado en %s mm", segmento, posicion)
        except Exception:
            log.exception("No se pudo registrar el segmento %d", segmento)
        finally:
            self._ocupado.release()

    def _guardar_csv(self, fecha, segmento, posicion, espectro):
        nuevo = not os.path.exists(self.ruta_csv)
        with open(self.ruta_csv, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if nuevo:
                w.writerow(["fecha_utc", "segmento", "posicion_mm"] + [f"{nm}nm" for _, nm in CANALES])
            fila = [fecha, segmento, "" if posicion is None else f"{posicion:.4f}"]
            fila += [f"{espectro[nm]:.4f}" if espectro else "" for _, nm in CANALES]
            w.writerow(fila)
