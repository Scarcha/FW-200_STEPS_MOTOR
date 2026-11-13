"""Bucle principal: eventos → máquina de estados → órdenes al carro y al registro.

Estados:
  HOMING  al arrancar; los botones no hacen nada
  LISTO   ALEJAR/ACERCAR mueven mientras se mantienen; SEGMENTO n registra
  ERROR   motor detenido; mantener ALEJAR + ACERCAR a la vez reintenta el homing
"""
import logging
import queue
from enum import Enum

from app.carro import ACERCAR, ALEJAR

log = logging.getLogger("folara")


class Estado(Enum):
    HOMING = "HOMING"
    LISTO = "LISTO"
    ERROR = "ERROR"


COLORES = {Estado.HOMING: (255, 200, 0), Estado.LISTO: (80, 255, 80), Estado.ERROR: (255, 70, 70)}


class Supervisor:
    def __init__(self, carro, registrador, enviador, espectro, leds, pantalla):
        self.carro = carro
        self.registrador = registrador
        self.enviador = enviador
        self.espectro = espectro
        self.leds = leds
        self.pantalla = pantalla
        self.botones = None  # se asigna después, porque los botones publican aquí
        self.eventos = queue.Queue()
        self.estado = None
        self.causa_error = ""

    def publicar(self, evento: str, *args):
        """Seguro desde cualquier hilo (callbacks de GPIO, carro, señales)."""
        self.eventos.put((evento, args))

    def ejecutar(self, detener):
        self._ir_a(Estado.HOMING)
        while not detener.is_set():
            try:
                evento, args = self.eventos.get(timeout=0.1)
                self._manejar(evento, *args)
            except queue.Empty:
                pass
            except Exception:
                log.exception("Falla manejando un evento")
            self.pantalla.actualizar(self._lineas(), COLORES[self.estado])

    # ---------- máquina de estados ----------

    def _ir_a(self, estado: Estado, causa: str = ""):
        log.info("Estado %s → %s %s", self.estado and self.estado.value, estado.value, causa)
        self.estado = estado
        self.causa_error = causa
        if estado is Estado.HOMING:
            self.carro.homing()
        elif estado is Estado.ERROR:
            self.carro.parar()

    def _manejar(self, evento: str, *args):
        if evento == "HOMING_FIN":
            ok, mensaje = args
            (log.info if ok else log.error)(mensaje)
            self._ir_a(Estado.LISTO) if ok else self._ir_a(Estado.ERROR, mensaje)
            return

        if self.estado is Estado.ERROR:
            if evento in ("ALEJAR_ON", "ACERCAR_ON") and self.botones and self.botones.ambos_direccion:
                self._ir_a(Estado.HOMING)
            return

        if self.estado is not Estado.LISTO:
            return

        if evento in ("ALEJAR_ON", "ACERCAR_ON"):
            if self.botones and self.botones.ambos_direccion:
                self.carro.parar()
            else:
                self.carro.jog(ALEJAR if evento == "ALEJAR_ON" else ACERCAR)
        elif evento in ("ALEJAR_OFF", "ACERCAR_OFF"):
            self.carro.parar()
        elif evento == "SEGMENTO":
            if not self.registrador.registrar(args[0]):
                log.info("Segmento %d ignorado: hay un registro en curso", args[0])

    # ---------- pantalla ----------

    def _lineas(self):
        pos = self.carro.posicion_mm
        cabecera = self.estado.value + (f": {self.causa_error}" if self.causa_error else "")
        lineas = [
            cabecera,
            "Posicion: " + ("--" if pos is None else f"{pos:8.3f} mm")
            + (f"   v {self.carro.velocidad_mm_s:+.2f} mm/s" if self.carro.velocidad_mm_s else ""),
            "LED: " + ("ON" if self.leds.encendido else "OFF")
            + "   Espectrometro: " + ("OK" if self.espectro.disponible else "no conectado"),
        ]
        envio = f"Pendientes de envio: {self.enviador.pendientes}"
        if not self.enviador.configurado:
            envio += " (API sin configurar)"
        elif self.enviador.ultimo_error:
            envio += f" ({self.enviador.ultimo_error})"
        lineas.append(envio)
        if self.registrador.ultimo:
            seg, fecha = self.registrador.ultimo
            lineas.append(f"Ultimo segmento: {seg}  {fecha}")
        if self.estado is Estado.ERROR:
            lineas.append("Mantener ambos botones de direccion para reintentar")
        return lineas
