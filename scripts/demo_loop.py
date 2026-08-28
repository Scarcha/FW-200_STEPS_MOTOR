import time
import random
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


from hal_bsp.stepper_driver import StepperDriver
from hal_bsp.home_sensor import HomeSensor
from hal_bsp.camera import Camera
from app.calibration_store import CalibrationStore
from app.motion_profile import MotionProfile
from app.autofocus_algorithm import AutofocusAlgorithm
from app.state_machine import StateMachine, State
from app.command_dispatcher import CommandDispatcher
from app.focus_score import laplacian_variance

def fake_score_fn() -> float:
    return random.random()

def wait_until_state(fsm, target_state, timeout_s=10000):
    start = time.time()
    while fsm.state != target_state:
        fsm._run_current_state_action()
        time.sleep(0.2)
        if time.time() - start > timeout_s:
            return False
    return True


def main():
    cam = Camera(resolution=(1332, 990))
    cam.picam2.set_controls({"AeEnable": False, "ExposureTime": 500000, "AnalogueGain": 4.0})

    def score_fn():
        frame = cam.capture_frame()
        return laplacian_variance(frame)
    
    stepper = StepperDriver()
    sensor = HomeSensor()
    calibration = CalibrationStore("calibration.json")
    motion = MotionProfile(stepper, sensor, calibration)
    autofocus = AutofocusAlgorithm(motion, score_fn=score_fn)
    fsm = StateMachine(motion, autofocus)
    cmd = CommandDispatcher(fsm)

    cmd.dispatch("HOME")
    print("HOMING")
    wait_until_state(fsm, State.IDLE)
    time.sleep(1)

    cmd.dispatch("MOVE", 76)
    print("MOVING")
    wait_until_state(fsm, State.IDLE)
    time.sleep(1)

    cam.start_recording("convergencia.h264")

    cmd.dispatch("AUTOFOCUS")
    print("FOCUSING")
    wait_until_state(fsm, State.FOCUSED)
    cam.stop_recording()
    time.sleep(1)
    print("FOCUSED")
    print(f"Final Position: {motion.motion_get_position()} mm")

    while True:
        fsm._run_current_state_action()
        time.sleep(0.2)


if __name__ == "__main__":
    main()