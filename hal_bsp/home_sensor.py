from gpiozero import Button

class HomeSensor:
    def __init__(self):
        self.button = Button(23, pull_up=True, bounce_time=0.01)

    def is_triggered(self) -> bool:
        return self.button.is_pressed

    def on_triggered(self, callback):
        self.button.when_pressed = callback