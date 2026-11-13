from typing import Callable
from app.motion_profile import MotionProfile

class AutofocusAlgorithm:
    UMBRAL_CONVERGENCIA_MM = 0.005  

    def __init__(
        self, 
        motion: MotionProfile, 
        score_fn: Callable[[], float], 
        coarse_step_mm: float = 0.02, 
        sweep_range_mm: float = 95
    ):
        self.motion = motion
        self.score_fn = score_fn
        self.coarse_step_mm = coarse_step_mm
        self.sweep_range_mm = sweep_range_mm  
        self.reset()

    def coarse_step(self) -> str:
        """Avanza de forma continua en una sola dirección registrando el perfil de foco."""
        if self.coarse_start_position is None:
            self.coarse_start_position = self.motion.motion_get_position()
            if self.coarse_start_position is None:
                return "ERROR"
            self.coarse_target_end = min(
                self.motion.RECORRIDO_MAXIMO_MM, 
                self.coarse_start_position + self.sweep_range_mm
            )

        current_pos = self.motion.motion_get_position()
        next_pos = current_pos + self.coarse_step_mm

        if next_pos > self.coarse_target_end or next_pos >= self.motion.RECORRIDO_MAXIMO_MM:
            if not self.coarse_samples:
                return "LIMIT_REACHED"
            
            best_sample = max(self.coarse_samples, key=lambda item: item[1])
            self.coarse_best_position, self.coarse_best_score = best_sample
            return "COARSE_DONE"

        self.motion.motion_move_to(next_pos)
        actual_pos = self.motion.motion_get_position()
        score = self.score_fn()
        
        self.coarse_samples.append((actual_pos, score))
        return "CONTINUE"

    def _start_fine_phase(self):
        """Centra la ventana fina alrededor del pico global encontrado."""
        if self.coarse_best_position is None:
            self.coarse_best_position = self.motion.motion_get_position()

        window = self.coarse_step_mm
        self.fine_hi = min(self.motion.RECORRIDO_MAXIMO_MM, self.coarse_best_position + window)
        self.fine_lo = max(0.0, self.coarse_best_position - window)
        
        self.fine_best_pos = self.coarse_best_position
        self.fine_best_score = self.coarse_best_score or 0.0

    def fine_step(self) -> str:
        """Búsqueda ternaria refinada en la vecindad del pico."""
        interval = self.fine_hi - self.fine_lo

        if interval <= self.UMBRAL_CONVERGENCIA_MM:
            if self.fine_best_pos is not None:
                self.motion.motion_move_to(self.fine_best_pos)
            return "CONVERGED"

        fine_m1 = self.fine_lo + interval / 3.0
        fine_m2 = self.fine_hi - interval / 3.0

        self.motion.motion_move_to(fine_m1)
        score_m1 = self.score_fn()
        if score_m1 > self.fine_best_score:
            self.fine_best_score = score_m1
            self.fine_best_pos = fine_m1

        self.motion.motion_move_to(fine_m2)
        score_m2 = self.score_fn()
        if score_m2 > self.fine_best_score:
            self.fine_best_score = score_m2
            self.fine_best_pos = fine_m2

        if score_m1 >= score_m2:
            self.fine_hi = fine_m2
        else:
            self.fine_lo = fine_m1

        return "CONTINUE"

    def reset(self):
        self.coarse_start_position = None
        self.coarse_target_end = None
        self.coarse_samples = []  
        self.coarse_best_position = None
        self.coarse_best_score = None
        
        self.fine_lo = None
        self.fine_hi = None
        self.fine_best_pos = None
        self.fine_best_score = 0.0