from gpiozero import DigitalOutputDevice
import time

class StepperDriver:
    PULSE_WIDTH_S = 0.000010  # 10 microsegundos

    def __init__(self, step_delay: float = 0.0005):
        self.step_pin = DigitalOutputDevice(17, active_high=True, initial_value=False) 
        self.dir_pin = DigitalOutputDevice(27, active_high=True, initial_value=False)
        self.enable_pin = DigitalOutputDevice(22, active_high=False, initial_value=False)  
        self._abort = False
        self.step_delay = step_delay 

    def set_speed_mm_s(self, speed_mm_s: float, pasos_por_mm: float = 400.0):
        """Calcula el retardo necesario para una velocidad lineal en mm/s."""
        if speed_mm_s <= 0:
            return
        period = 1.0 / (speed_mm_s * pasos_por_mm)
        self.step_delay = max(0.00005, period - self.PULSE_WIDTH_S)

    def set_speed_rpm(self, rpm: float, pasos_por_vuelta: int = 3200):
        """Calcula el retardo para una velocidad de giro en RPM."""
        if rpm <= 0:
            return
        steps_per_sec = (rpm * pasos_por_vuelta) / 60.0
        period = 1.0 / steps_per_sec
        self.step_delay = max(0.00005, period - self.PULSE_WIDTH_S)

    def abort(self):
        self._abort = True

    def clear_abort(self):
        """Descarta un abort que llegó cuando el motor no estaba moviéndose."""
        self._abort = False

    def set_direction(self, direction: str) -> int:
        if direction == "forward":
            self.dir_pin.on()
            return 0
        elif direction == "backward":
            self.dir_pin.off()
            return 0
        else:
            return -1

    def step(self, n_pulsos: int) -> int:
        steps = 0
        if n_pulsos <= 0:
            return -1
            
        for _ in range(n_pulsos):
            if self._abort:
                self._abort = False
                break
                
            self.step_pin.on()
            time.sleep(self.PULSE_WIDTH_S)
            
            self.step_pin.off()
            time.sleep(self.step_delay)
            
            steps += 1
            
        return steps

    def enable(self) -> int:
        self.enable_pin.on()
        return 0

    def disable(self) -> int:
        self.enable_pin.off()
        return 0

    def set_hold_current(self) -> int:
        return self.disable()