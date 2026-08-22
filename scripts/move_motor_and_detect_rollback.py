from hal_bsp import stepper_driver, home_sensor

sensor = home_sensor.HomeSensor()
motor = stepper_driver.StepperDriver()

sensor.on_triggered(motor.abort())

if sensor.is_triggered():
    print("Home sensor is triggered. Aborting stepper movement.")
else:
    motor.enable()
    motor.set_direction("forward")
    motor.step(100000)
    motor.set_hold_current()