from picamera2 import Picamera2
from picamera2.encoders import H264Encoder

class Camera:
    def __init__(self, resolution=(4056, 3040)):
        self.resolution = resolution
        self.picam2 = Picamera2()
        config = self.picam2.create_video_configuration(main={"size": self.resolution},
                                                        controls={"FrameDurationLimits": (100, 1000000)})
        self.picam2.configure(config)
        self.picam2.start()

    def capture_frame(self):
        return self.picam2.capture_array()

    def start_recording(self, filename):
        encoder = H264Encoder()
        self.picam2.start_recording(encoder, filename)

    def stop_recording(self):
        self.picam2.stop_recording()