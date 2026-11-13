# PASOS_POR_MM = (200 * 16) / 8 = 400 pasos por mm
from hal_bsp.stepper_driver import StepperDriver
from hal_bsp.home_sensor import HomeSensor
from app.calibration_store import CalibrationStore

class MotionProfile:
    PASOS_POR_MM = 1600
    RECORRIDO_MAXIMO_MM = 120
    margen_seguridad = 1.5
    BACKOFF_MM = 3
    CALIBRATION_ITER = 5
    def __init__(self, motor: StepperDriver, sensor: HomeSensor, calibration: CalibrationStore):
        self.motor = motor
        self.sensor = sensor
        self.calibration = calibration
        self.position_mm = None 
        sensor.on_triggered(self.motor.abort)
        self.n_pasos = self._mm_to_steps(self.RECORRIDO_MAXIMO_MM * self.margen_seguridad)
        self.BACKLASH_OVERSHOOT_MM = self.calibration.get_backlash_mm()
        if self.BACKLASH_OVERSHOOT_MM is None:
            self.BACKLASH_OVERSHOOT_MM = 1.0


    def _mm_to_steps(self, mm:float) -> int:
        return round(mm * self.PASOS_POR_MM)

    def _steps_to_mm(self, steps:int) -> float:
        return steps / self.PASOS_POR_MM

    def _move_until_home(self, direction:str) -> int:
        self.motor.enable()
        self.motor.set_direction(direction)
        steps =self.motor.step(self.n_pasos)
        return steps

    def motion_home(self) -> int:
        if self.motor.enable() == -1:
            return -1
        if self.sensor.is_triggered():
            if self.motor.set_direction("forward") == -1:
                return -1
            steps = self._mm_to_steps(self.BACKOFF_MM)
            self.motor.step(steps)
        result = self._move_until_home("backward")
        if self.n_pasos != result:
            self.position_mm = 0
            return 0
        else:
            return -1

    def motion_get_position(self) -> float | None:
        return self.position_mm

    def motion_hold(self) -> int:
        return self.motor.set_hold_current()

    def motion_move_to(self, target_mm) -> int:
        if self.position_mm is None:
            return -1
        if target_mm < self.position_mm:
            direction = "backward"
        else:
            direction = "forward"

        self.motor.enable()
        self.motor.set_direction(direction)
        steps_to_move = self._mm_to_steps(abs(target_mm - self.position_mm))
        if direction == "backward":
            self.motor.step(steps_to_move + self._mm_to_steps(self.BACKLASH_OVERSHOOT_MM))
            self.position_mm = target_mm - self.BACKLASH_OVERSHOOT_MM
            if self.motion_move_to(target_mm) != 0:
                return -1
            return 0
        else:
            self.motor.step(steps_to_move)
        self.position_mm = target_mm
        return 0

    def motion_move_relative(self, delta_mm) -> int:
        if self.position_mm is None:
            return -1
        target_mm = self.position_mm + delta_mm
        return self.motion_move_to(target_mm)

    def calibrate_backlash(self) -> int:
        backlash_steps = []
        if self.position_mm is None:
            return -1
        for i  in range(self.CALIBRATION_ITER):
            self._move_until_home("backward")
            self.motor.set_direction("forward")
            self.motor.step(self._mm_to_steps(self.BACKOFF_MM))
            steps_back = self._move_until_home("backward")
            backlash_step = steps_back - self._mm_to_steps(self.BACKOFF_MM)
            if backlash_step > 0:
                backlash_steps.append(backlash_step)

        if backlash_steps is None or len(backlash_steps) == 0:
            return -1
        
        promedio_steps = sum(backlash_steps) / len(backlash_steps)
        backlash_mm = self._steps_to_mm(promedio_steps)
        self.calibration.set_backlash_mm(backlash_mm)
        self.BACKLASH_OVERSHOOT_MM = backlash_mm

        self.motion_hold()  
        return backlash_mm

    def motion_invalidate_position(self):
        self.position_mm = None

