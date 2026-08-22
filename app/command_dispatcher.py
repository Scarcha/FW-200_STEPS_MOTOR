from app.state_machine import StateMachine

class CommandDispatcher:
    position_commands = {
        "MOVE",
        "AUTOFOCUS",
        "CALIBRATE",
    }
    def __init__(self, fsm: StateMachine):
        self.fsm = fsm

    def dispatch(self, command: str, target_mm: float=None) -> bool:
        if command in self.position_commands and not self.fsm.is_position_known():
            return False
        res = self.fsm.handle_command(command, target_mm)
        return res