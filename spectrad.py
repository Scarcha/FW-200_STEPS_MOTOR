#!/usr/bin/env python3
"""Spectra: firmware de campo. Se ejecuta como servicio (systemd/spectra.service).

Arranque:
  1. LED, motor y cámara son obligatorios: si alguno falla, el proceso termina
     con código 1 y systemd lo reintenta.
  2. El AS7265x es opcional: si falta, se sigue sin espectro.
  3. Homing una vez; después, jog con los botones y registro por segmento.
"""
import argparse
import logging
import os
import signal
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import cargar_config

log = logging.getLogger("spectra")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", help="ruta a config.toml")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = cargar_config(args.config)

    detener = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: detener.set())

    from app.carro import Carro
    from app.envio import Enviador
    from app.espectro import Espectrometro
    from app.registro import Registrador
    from app.supervisor import Supervisor
    from hal_bsp.camera import Camera
    from hal_bsp.home_sensor import HomeSensor
    from hal_bsp.led_driver import LedDriver
    from hal_bsp.stepper_driver import StepperDriver
    from interfaces.botones import Botones
    from interfaces.pantalla import Pantalla

    abiertos = []  # se cierran en orden inverso al salir

    def cerrar_todo():
        for nombre, cerrar in reversed(abiertos):
            try:
                cerrar()
            except Exception as e:
                log.warning("Al cerrar %s: %s", nombre, e)

    try:
        # --- obligatorios ---
        try:
            leds = LedDriver(cfg["gpio"]["leds"], cfg["gpio"]["leds_activo_alto"])
            leds.encender()
            abiertos.append(("LED", leds.close))
        except Exception as e:
            log.critical("No se pudo controlar los LED: %s", e)
            return 1
        try:
            motor = StepperDriver()
            home = HomeSensor()
        except Exception as e:
            log.critical("No se pudo iniciar el driver del motor o el home: %s", e)
            return 1
        try:
            cc = cfg["camara"]
            camara = Camera(resolution=tuple(cc["resolucion"]), fps=cc["fps"],
                            preview=cc["vista_previa"], preview_window=tuple(cc["ventana"]))
            abiertos.append(("cámara", camara.close))
        except Exception as e:
            log.critical("No se pudo iniciar la cámara: %s", e)
            return 1

        # --- opcional ---
        espectro = Espectrometro()
        if espectro.iniciar():
            log.info("AS7265x conectado")
        else:
            log.warning("Sin AS7265x: se registra sin espectro")

        # --- servicios ---
        enviador = Enviador(cfg["api"], cfg["datos"]["carpeta"])
        enviador.start()
        abiertos.append(("envío", enviador.cerrar))

        supervisor = None
        carro = Carro(motor, home, cfg["motor"],
                      al_terminar_homing=lambda ok, msg: supervisor.publicar("HOMING_FIN", ok, msg))
        registrador = Registrador(cfg["dispositivo"], cfg["datos"]["carpeta"], carro, espectro, enviador)
        pantalla = Pantalla(camara, tuple(cc["resolucion"]))
        supervisor = Supervisor(carro, registrador, enviador, espectro, leds, pantalla)
        carro.start()
        abiertos.append(("carro", carro.cerrar))
        supervisor.botones = Botones(cfg["gpio"], supervisor.publicar)
        abiertos.append(("botones", supervisor.botones.close))

        log.info("Spectra en marcha")
        supervisor.ejecutar(detener)
        log.info("Deteniendo")
        return 0
    finally:
        cerrar_todo()


if __name__ == "__main__":
    sys.exit(main())
