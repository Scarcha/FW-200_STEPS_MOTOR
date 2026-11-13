"""Franja de estado dibujada sobre la vista previa de la cámara."""
import logging
import time

import numpy as np

log = logging.getLogger("folara.pantalla")

try:
    import cv2
except ImportError:  # sin OpenCV, la vista previa funciona sin texto
    cv2 = None


class Pantalla:
    PERIODO_S = 0.2  # máximo 5 actualizaciones por segundo

    def __init__(self, camara, tamano):
        self.camara = camara
        self.ancho, self.alto = tamano
        self._ultimo = None
        self._t = 0.0
        if cv2 is None:
            log.warning("OpenCV no está instalado: sin texto sobre el video")

    def actualizar(self, lineas, color_estado=(255, 255, 255)):
        if cv2 is None or lineas == self._ultimo or time.monotonic() - self._t < self.PERIODO_S:
            return
        self._ultimo, self._t = lineas, time.monotonic()
        escala = self.alto / 1100
        grosor = max(1, round(escala * 2))
        alto_linea = round(40 * escala)
        img = np.zeros((self.alto, self.ancho, 4), dtype=np.uint8)
        img[: alto_linea * len(lineas) + alto_linea // 2, :] = (0, 0, 0, 140)
        for i, texto in enumerate(lineas):
            color = (*color_estado, 255) if i == 0 else (255, 255, 255, 255)
            cv2.putText(img, texto, (round(12 * escala) + 4, alto_linea * (i + 1)),
                        cv2.FONT_HERSHEY_SIMPLEX, escala, color, grosor, cv2.LINE_AA)
        try:
            self.camara.set_overlay(img)
        except Exception as e:
            log.warning("No se pudo dibujar la franja: %s", e)
