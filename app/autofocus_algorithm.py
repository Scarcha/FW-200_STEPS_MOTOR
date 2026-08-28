from typing import Callable
from app.motion_profile import MotionProfile

class AutofocusAlgorithm:
    UMBRAL_CONVERGENCIA_MM = 0.005
    def __init__(self, motion: MotionProfile, score_fn: Callable[[], float], coarse_step_mm: float=0.3):
        self.motion = motion
        self.score_fn = score_fn
        self.coarse_step_mm = coarse_step_mm
        self.reset()

    def coarse_step(self) -> str:
        next_position = self.coarse_current_position
        if self.coarse_direction == "forward":
            next_position = self.coarse_current_position + self.coarse_step_mm
            if next_position >= self.motion.RECORRIDO_MAXIMO_MM:
                return "LIMIT_REACHED"
            self.motion.motion_move_relative(self.coarse_step_mm)
        else:
            next_position = self.coarse_current_position - self.coarse_step_mm
            if next_position <= 0:
                return "LIMIT_REACHED"
            self.motion.motion_move_relative(-self.coarse_step_mm)

        self.coarse_current_position = self.motion.motion_get_position()
        self.coarse_current_score = self.score_fn()

        if self.coarse_best_score is None:
            self.coarse_best_score = self.coarse_current_score
            self.coarse_best_position = self.coarse_current_position
            return "CONTINUE"

        elif self.coarse_current_score > self.coarse_best_score:
            self.coarse_best_score = self.coarse_current_score
            self.coarse_best_position = self.coarse_current_position
            return "CONTINUE"

        else:
            return "COARSE_DONE"

    def _start_fine_phase(self):
        high =  self.coarse_best_position + self.coarse_step_mm
        low = self.coarse_best_position - self.coarse_step_mm
        if high > self.motion.RECORRIDO_MAXIMO_MM:
            high = self.motion.RECORRIDO_MAXIMO_MM
        if low < 0:
            low = 0
        self.fine_iteration_count = 0
        self.fine_hi = high
        self.fine_lo = low

    def fine_step(self) -> str:
        interval = self.fine_hi-self.fine_lo
        fine_m1 = self.fine_lo + interval/3.0
        fine_m2 = self.fine_hi-interval/3.0
        self.motion.motion_move_to(fine_m1)
        fine_score_m1  = self.score_fn()
        self.motion.motion_move_to(fine_m2)
        fine_score_m2 = self.score_fn()

        if fine_score_m1 >= fine_score_m2:
            self.fine_hi = fine_m2
        else:
            self.fine_lo = fine_m1

        self.fine_iteration_count += 1

        interval = self.fine_hi-self.fine_lo

        if interval <= self.UMBRAL_CONVERGENCIA_MM:
            return "CONVERGED"
        else:
            return "CONTINUE"

    def reset(self):
        self.coarse_direction = "forward"
        self.coarse_best_position = None
        self.coarse_current_position = self.motion.motion_get_position()
        self.coarse_current_score =  None
        self.coarse_best_score = None
        self.fine_lo = None
        self.fine_hi = None
        self.fine_iteration_count = None