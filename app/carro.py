"""Hilo dueño del motor: homing al arrancar y jog mientras se mantiene un botón.

La posición se lleva contando los pasos que efectivamente dio el driver,
así no depende de que la velocidad real coincida con la pedida.
"""
import logging
import queue
import threading
import time

log = logging.getLogger("folara.carro")

ALEJAR = +1   # "forward" del driver: se aleja del microswitch
ACERCAR = -1  # "backward": va hacia el microswitch


class Carro(threading.Thread):
    TRAMO_S = 0.02  # el jog avanza en tramos de 20 ms para responder rápido al soltar

    def __init__(self, motor, home, cfg: dict, al_terminar_homing):
        super().__init__(name="carro", daemon=True)
        self.motor = motor
        self.home = home
        self.al_terminar_homing = al_terminar_homing  # f(ok: bool, mensaje: str)

        self.pasos_mm = cfg["pasos_por_mm"]
        self.max_pasos = round(cfg["recorrido_max_mm"] * self.pasos_mm)
        self.v_homing = cfg["velocidad_homing_mm_s"]
        self.v_homing_lento = cfg["velocidad_homing_lento_mm_s"]
        self.retroceso = round(cfg["retroceso_homing_mm"] * self.pasos_mm)
        self.pos_inicial = round(cfg["posicion_inicial_mm"] * self.pasos_mm)
        self.v_jog = cfg["velocidad_jog_mm_s"]
        self.v_jog_rapida = cfg["velocidad_jog_rapida_mm_s"]
        self.t_rapida = cfg["segundos_hasta_rapida"]
        self.holgura = round(cfg["holgura_mm"] * self.pasos_mm)
        self.invertir = bool(cfg.get("invertir_direccion", False))

        self._ordenes = queue.Queue()
        self._fin = threading.Event()
        self._cancelar = threading.Event()
        self._lock = threading.Lock()
        self._pasos = None          # None = sin referencia (falta homing)
        self._sentido = None        # último sentido usado, para la holgura
        self._holgura_pendiente = 0
        self._v_actual = None
        self._jog = None            # (sentido, t_inicio) mientras hay jog
        self.velocidad_mm_s = 0.0   # para mostrar en pantalla
        self.ocupado = False

        home.on_triggered(motor.abort)

    # ---------- API para el hilo principal ----------

    def homing(self):
        self._cancelar.clear()
        self._ordenes.put(("homing",))

    def jog(self, sentido: int):
        self._ordenes.put(("jog", sentido))

    def parar(self):
        self._cancelar.set()
        if self.ocupado:
            self.motor.abort()  # corta el movimiento largo del homing
        self._ordenes.put(("parar",))

    def cerrar(self):
        self.parar()
        self._fin.set()
        self.join(timeout=2)
        self.motor.disable()

    @property
    def posicion_mm(self):
        with self._lock:
            return None if self._pasos is None else self._pasos / self.pasos_mm

    @property
    def referenciado(self) -> bool:
        return self._pasos is not None

    # ---------- hilo ----------

    def run(self):
        while not self._fin.is_set():
            try:
                orden = self._ordenes.get_nowait() if self._jog else self._ordenes.get(timeout=0.05)
            except queue.Empty:
                orden = None
            try:
                if orden:
                    self._atender(orden)
                if self._jog:
                    self._avanzar_jog()
            except Exception:
                log.exception("Falla en el hilo del carro")
                self._jog = None
                self.velocidad_mm_s = 0.0

    def _atender(self, orden):
        tipo = orden[0]
        if tipo == "parar":
            self._jog = None
            self.velocidad_mm_s = 0.0
        elif tipo == "jog":
            if self._pasos is None:
                log.warning("Jog ignorado: falta homing")
                return
            self._cancelar.clear()
            self._jog = (orden[1], time.monotonic())
        elif tipo == "homing":
            self._jog = None
            self._homing()

    # ---------- movimiento ----------

    def _mover(self, sentido: int, n: int, v_mm_s: float, contar: bool = True) -> int:
        """Da hasta n pasos. Devuelve los que dio. Si contar, actualiza la posición."""
        if n <= 0:
            return 0
        if v_mm_s != self._v_actual:
            self.motor.set_speed_mm_s(v_mm_s, pasos_por_mm=self.pasos_mm)
            self._v_actual = v_mm_s
        adelante = (sentido == ALEJAR) != self.invertir
        self.motor.set_direction("forward" if adelante else "backward")
        if sentido != self._sentido:
            self._holgura_pendiente = self.holgura if self._sentido is not None else 0
            self._sentido = sentido
        self.motor.clear_abort()
        dados = max(0, self.motor.step(n))
        tomados = min(dados, self._holgura_pendiente)  # pasos que solo recogen la holgura
        self._holgura_pendiente -= tomados
        if contar and self._pasos is not None:
            with self._lock:
                self._pasos += sentido * (dados - tomados)
        return dados

    def _fijar_cero(self):
        with self._lock:
            self._pasos = 0
        self._sentido = ACERCAR
        self._holgura_pendiente = 0

    def _avanzar_jog(self):
        sentido, t0 = self._jog
        if sentido == ACERCAR and self.home.is_triggered():
            self._fijar_cero()
            return self._fin_jog("Jog: llegó al home, posición re-referenciada a 0")
        restante = self.max_pasos - self._pasos if sentido == ALEJAR else None
        if restante is not None and restante <= 0:
            return self._fin_jog("Jog: límite de recorrido")

        v = self.v_jog_rapida if time.monotonic() - t0 >= self.t_rapida else self.v_jog
        self.velocidad_mm_s = v * sentido
        n = max(1, round(v * self.pasos_mm * self.TRAMO_S))
        if restante is not None:
            n = min(n, restante + self._holgura_pendiente)
        self._mover(sentido, n, v)

    def _fin_jog(self, motivo: str):
        log.info(motivo)
        self._jog = None
        self.velocidad_mm_s = 0.0

    # ---------- homing ----------

    def _homing(self):
        self.ocupado = True
        with self._lock:
            self._pasos = None
        try:
            ok, mensaje = self._homing_pasos()
        except Exception as e:
            log.exception("Falla durante el homing")
            ok, mensaje = False, f"Falla durante el homing: {e}"
        if not ok:
            with self._lock:
                self._pasos = None
        self.ocupado = False
        self.velocidad_mm_s = 0.0
        self.al_terminar_homing(ok, mensaje)

    def _homing_pasos(self):
        self.motor.enable()
        tope = round(self.max_pasos * 1.5)

        if self.home.is_triggered():
            self._mover(ALEJAR, self.retroceso, self.v_homing, contar=False)
            if self.home.is_triggered():
                return False, "El microswitch sigue presionado tras alejarse"

        self.velocidad_mm_s = -self.v_homing
        self._mover(ACERCAR, tope, self.v_homing, contar=False)
        if self._cancelar.is_set():
            return False, "Homing cancelado"
        if not self.home.is_triggered():
            return False, "No se encontró el microswitch de home"

        # Segunda aproximación, lenta, para que el cero sea repetible
        self._mover(ALEJAR, self.retroceso, self.v_homing, contar=False)
        self.velocidad_mm_s = -self.v_homing_lento
        self._mover(ACERCAR, self.retroceso * 2, self.v_homing_lento, contar=False)
        if self._cancelar.is_set():
            return False, "Homing cancelado"
        if not self.home.is_triggered():
            return False, "El microswitch no respondió en la aproximación lenta"
        self._fijar_cero()

        if self.pos_inicial > 0:
            self.velocidad_mm_s = self.v_homing
            self._mover(ALEJAR, self.pos_inicial + self.holgura, self.v_homing)
            if self._cancelar.is_set():
                return False, "Homing cancelado"
        return True, f"Homing OK, carro en {self.posicion_mm:.3f} mm"
