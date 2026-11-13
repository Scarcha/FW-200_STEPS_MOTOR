from enum import Enum, auto
from app.motion_profile import MotionProfile
from app.autofocus_algorithm import AutofocusAlgorithm

class State(Enum):
    IDLE = auto()
    HOMING = auto()
    CALIBRATING = auto()
    MOVING = auto()
    SCANNING = auto()
    FOCUSED = auto()
    ERROR = auto()

class StateMachine:
    transition_table = {
        (State.IDLE, "HOME"): State.HOMING,
        (State.IDLE, "MOVE"): State.MOVING,
        (State.IDLE, "AUTOFOCUS"): State.SCANNING,
        (State.IDLE, "CALIBRATE"): State.CALIBRATING,
        (State.HOMING, "HOMING_OK"): State.IDLE,
        (State.HOMING, "HOMING_ERROR"): State.ERROR,
        (State.CALIBRATING, "CALIBRATION_DONE"): State.IDLE,
        (State.CALIBRATING, "CALIBRATION_ERROR"): State.ERROR,
        (State.MOVING, "MOVE_DONE"): State.IDLE,
        (State.MOVING, "MOVE_ERROR"): State.ERROR,
        (State.SCANNING, "CONVERGED"): State.FOCUSED,
        (State.SCANNING, "LIMIT_REACHED"): State.ERROR,
        (State.SCANNING, "STOP"): State.IDLE,
        (State.FOCUSED, "AUTOFOCUS"): State.SCANNING,
        (State.FOCUSED, "MOVE"): State.MOVING,
        (State.ERROR, "RESET"): State.IDLE,
    }

    def __init__(self, motion: MotionProfile, scanner: AutofocusAlgorithm):
        self.state = State.IDLE
        self.motion = motion
        self.scanner = scanner
        self.target_mm = None
        self.scan_phase = None

    def handle_command(self, command: str, target_mm: float = None) -> bool:
        key = (self.state, command)
        if key not in self.transition_table:
            return False
        new_state = self.transition_table[key]
        
        if self.state is State.SCANNING and new_state is not State.SCANNING:
            self.scan_phase = None
        elif self.state is State.ERROR:
            self.motion.motion_invalidate_position()
            
        if new_state is State.FOCUSED:
            self.motion.motion_hold()
            
        self.state = new_state
        self.target_mm = target_mm
        return True

    def _do_homing(self) -> str:
        err = self.motion.motion_home()
        if err == 0:
            return "HOMING_OK"
        else:
            return "HOMING_ERROR"

    def _do_calibrating(self) -> str:
        err = self.motion.calibrate_backlash()
        if err > 0:
            return "CALIBRATION_DONE"
        else:
            return "CALIBRATION_ERROR"

    def _do_moving(self) -> str:
        if self.target_mm is None:
            return "MOVE_ERROR"
        err =  self.motion.motion_move_to(self.target_mm)
        if err == 0:
            return "MOVE_DONE"
        else:
            return "MOVE_ERROR"

    def _do_scanning(self) -> str:
        if self.scan_phase is None:
            self.scanner.reset()
            self.scan_phase = "COARSE"
        if self.scan_phase == "COARSE":
            res = self.scanner.coarse_step()
            if res == "COARSE_DONE":
                self.scanner._start_fine_phase()
                self.scan_phase = "FINE"
            return res
        elif self.scan_phase == "FINE":
            res = self.scanner.fine_step()
            return res

    def _run_current_state_action(self) -> None:
        if self.state == State.HOMING:
            ret = self._do_homing()
            self.handle_command(ret)
        elif self.state == State.CALIBRATING:
            ret = self._do_calibrating()
            self.handle_command(ret)
        elif self.state == State.MOVING:
            ret = self._do_moving()
            self.handle_command(ret)
        elif self.state == State.SCANNING:
            ret = self._do_scanning()
            self.handle_command(ret)
        else:
            pass

    def is_position_known(self) -> bool:
        if self.motion.motion_get_position() is None:
            return False
        else:
            return True