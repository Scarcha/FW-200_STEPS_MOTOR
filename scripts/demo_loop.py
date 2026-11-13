import time
import os
import sys
import csv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hal_bsp.stepper_driver import StepperDriver
from hal_bsp.home_sensor import HomeSensor
from hal_bsp.camera import Camera
from hal_bsp.AS7265x import AS7265x
from app.calibration_store import CalibrationStore
from app.motion_profile import MotionProfile
from app.autofocus_algorithm import AutofocusAlgorithm
from app.state_machine import StateMachine, State
from app.command_dispatcher import CommandDispatcher
from app.focus_score import laplacian_variance


CANALES = [
    ("A", 410), ("B", 435), ("C", 460), ("D", 485), ("E", 510), ("F", 535),
    ("G", 560), ("H", 585), ("R", 610), ("I", 645), ("S", 680), ("J", 705),
    ("T", 730), ("U", 760), ("V", 810), ("W", 860), ("K", 900), ("L", 940),
]


def iniciar_espectrometro():
    sensor = AS7265x()
    if not sensor.begin():
        raise SystemExit("No se encontró el AS7265x en el bus I2C")
    return sensor

def guardar_espectro(sensor, ruta_video, n_lecturas=5):
    """Toma n lecturas sin LEDs y las guarda con el mismo nombre del video."""
    ruta_csv = os.path.splitext(ruta_video)[0] + ".csv"
    with open(ruta_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tiempo"] + [f"{nm}nm" for _, nm in CANALES])
        for _ in range(n_lecturas):
            if not sensor.take_measurements():
                continue
            datos = sensor.get_all_outputs()
            w.writerow([f"{time.time():.3f}"] + [f"{datos[c]:.4f}" for c, _ in CANALES])
    return ruta_csv

def wait_until_state(fsm, target_state, timeout_s=300):
    start = time.time()
    while fsm.state != target_state:
        if fsm.state == State.ERROR:
            print("[ERROR] La máquina de estados cayó en ERROR.")
            return False
            
        fsm._run_current_state_action()
        time.sleep(0.05) 
        
        if time.time() - start > timeout_s:
            print(f"[TIMEOUT] No se alcanzó el estado {target_state} en {timeout_s}s.")
            return False
    return True


def main():
    cam = Camera(resolution=(1332, 990))
    def score_fn():
        frame = cam.capture_frame()
        return laplacian_variance(frame)
    espectrometro  = iniciar_espectrometro()
    stepper = StepperDriver()
    sensor = HomeSensor()
    calibration = CalibrationStore("calibration.json")
    motion = MotionProfile(stepper, sensor, calibration)
    autofocus = AutofocusAlgorithm(motion, score_fn=score_fn)
    fsm = StateMachine(motion, autofocus)
    cmd = CommandDispatcher(fsm)

    stepper.set_speed_mm_s(50)
    print("--- INICIANDO HOMING ---")
    cmd.dispatch("HOME")
    if not wait_until_state(fsm, State.IDLE):
        return

    print("--- INITIAL MOVEMENT ---")
    cmd.dispatch("MOVE", 37.4)
    if not wait_until_state(fsm, State.IDLE):
        return

    stepper.set_speed_mm_s(0.075) #0.075
    print("--- GRABANDO ---")
    ruta = cam.start_recording(raw=True)
    #cam.start_recording("/home/scarchat/FW-200_STEPS_MOTOR/barrido.mp4", raw=False)
    time.sleep(0.5)
    cmd.dispatch("MOVE", 38.2)
    if not wait_until_state(fsm, State.IDLE):
        return
    time.sleep(0.5)
    ruta = cam.stop_recording()
    print("Video guardado en", ruta)
    print("--- VIDEO TERMINADO ---")
    ruta_espectro = guardar_espectro(espectrometro, ruta)
    print("Espectro guardado en", ruta_espectro)
    # while True:
    #     fsm._run_current_state_action()
    #     time.sleep(0.5)


if __name__ == "__main__":
    main()