from gpiozero import DigitalOutputDevice
import time

class StepperDriver:
    def __init__(self):
        self.step_pin = DigitalOutputDevice(17, active_high = True, initial_value = False) 
        self.dir_pin = DigitalOutputDevice(27, active_high = True, initial_value = False)
        self.enable_pin = DigitalOutputDevice(22, active_high=False, initial_value=False)  
        self._abort = False

    def abort(self):
        self._abort = True

    def set_direction(self, direction) -> int:
            if direction == "forward":
                self.dir_pin.on()
                return 0
            elif direction == "backward":
                self.dir_pin.off()
                return 0
            else:
                return -1

        
    def step(self, n_pulsos) -> int:
        steps = 0
        if n_pulsos <= 0:
            return -1
        for _ in range(n_pulsos):
            if self._abort:
                self._abort = False
                break
            self.step_pin.on()
            time.sleep(0.0025)
            self.step_pin.off()
            time.sleep(0.0025)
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
    