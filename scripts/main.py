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
