import json

class CalibrationStore:
    def __init__(self, file_path):
        self.file_path = file_path

    def get_backlash_mm(self) -> float | None:
        try:
            with open(self.file_path, 'r') as f:
                data = json.load(f)
                return data.get('backlash_mm', None)
        except FileNotFoundError:
            return None

    def set_backlash_mm(self, backlash_mm: float) -> None:
        try:
            with open(self.file_path, 'r') as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        data['backlash_mm'] = backlash_mm
        with open(self.file_path, 'w') as f:
            json.dump(data, f, indent=4)