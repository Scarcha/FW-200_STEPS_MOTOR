import glob
import json
import os
import shutil
import subprocess
from datetime import datetime

from picamera2 import Picamera2, Preview
from picamera2.encoders import H264Encoder, Encoder
from picamera2.outputs import FfmpegOutput, FileOutput

RAM_DIR = "/dev/shm"
PREFIJO_RAW = "folara_raw_"


class Camera:
    def __init__(self, resolution=(1332, 990), fps=120, output_dir="~/videos",
                 preview=None, preview_window=(0, 0, 1920, 1080)):
        """preview: None, "qtgl" (con escritorio) o "drm" (solo consola)."""
        self.resolution = resolution
        self.fps = fps
        self.output_dir = os.path.expanduser(output_dir)
        os.makedirs(self.output_dir, exist_ok=True)
        self._raw = None  # datos de la grabación raw en curso
        self._destino = None  # ruta del video en curso, en cualquier modo

        self.picam2 = Picamera2()
        frame_us = int(1_000_000 / fps)
        config = self.picam2.create_video_configuration(
            main={"size": self.resolution, "format": "YUV420"},
            # Fija el modo del sensor; si no, Picamera2 elige 2028x1520 (~40 fps)
            sensor={"output_size": self.resolution, "bit_depth": 10},
            controls={"FrameDurationLimits": (100, frame_us), "AeEnable": True},
        )
        self.picam2.configure(config)
        if preview:
            x, y, w, h = preview_window
            tipo = {"qtgl": Preview.QTGL, "drm": Preview.DRM}[preview]
            self.picam2.start_preview(tipo, x=x, y=y, width=w, height=h)
        self.picam2.start()
        

    def set_overlay(self, rgba):
        """Imagen RGBA que se dibuja sobre la vista previa."""
        self.picam2.set_overlay(rgba)

    def close(self):
        self.picam2.stop_preview()
        self.picam2.stop()
        self.picam2.close()

    def capture_frame(self):
        frame = self.picam2.capture_array("main")
        h, w = self.resolution[1], self.resolution[0]
        return frame[:h, :w]

    # ---------- grabación ----------

    def start_recording(self, filename=None, raw=False):
        """Empieza a grabar. Sin filename, usa la fecha y hora.
        Devuelve la ruta del video final (.mkv si raw, .mp4 si no)."""
        nombre = filename or datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        nombre = os.path.splitext(os.path.basename(nombre))[0]

        if raw:
            self._destino = self._start_raw_recording(nombre)
            return self._destino

        destino = os.path.join(self.output_dir, nombre + ".mp4")
        self.picam2.start_recording(H264Encoder(), FfmpegOutput(destino))
        self._destino = destino
        return destino

    def stop_recording(self):
        self.picam2.stop_recording()
        destino, self._destino = self._destino, None
        if self._raw is not None:
            sesion, self._raw = self._raw, None
            return self._convert_to_mkv(sesion)
        return destino

    def segundos_raw_disponibles(self):
        """Cuántos segundos de raw caben hoy en /dev/shm."""
        main = self.picam2.camera_configuration()["main"]
        bytes_por_cuadro = main["stride"] * main["size"][1] * 3 // 2
        libre = shutil.disk_usage(RAM_DIR).free
        return libre / (bytes_por_cuadro * self.fps)

    # ---------- interno ----------

    def _start_raw_recording(self, nombre):
        self._limpiar_ram()
        base = os.path.join(RAM_DIR, PREFIJO_RAW + nombre)
        sesion = {
            "yuv": base + ".yuv",
            "json": base + ".json",
            "pts": base + "_pts.txt",
            "mkv": os.path.join(self.output_dir, nombre + ".mkv"),
        }
        self._write_metadata(sesion["json"])
        output = FileOutput(sesion["yuv"], pts=sesion["pts"])
        self.picam2.start_recording(Encoder(), output)
        self._raw = sesion
        return sesion["mkv"]

    def _write_metadata(self, metadata_file):
        config = self.picam2.camera_configuration()
        main = config["main"]
        metadata = {
            "width": main["size"][0], "height": main["size"][1],
            "stride": main["stride"], "format": main["format"],
            "fps": self.fps,
        }
        with open(metadata_file, "w") as f:
            json.dump(metadata, f, indent=2)

    def _convert_to_mkv(self, sesion):
        with open(sesion["json"]) as f:
            m = json.load(f)
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "yuv420p",
            "-video_size", f"{m['stride']}x{m['height']}",
            "-framerate", str(m["fps"]),
            "-i", sesion["yuv"],
            "-vf", f"crop={m['width']}:{m['height']}:0:0",
            "-c:v", "ffv1", sesion["mkv"],
        ]
        subprocess.run(cmd, check=True)  # si falla, el raw queda en /dev/shm

        # Los tiempos reales de cada cuadro se guardan junto al video
        shutil.move(sesion["pts"], os.path.splitext(sesion["mkv"])[0] + "_pts.txt")
        os.remove(sesion["yuv"])
        os.remove(sesion["json"])
        return sesion["mkv"]

    def _limpiar_ram(self):
        """Borra solo restos de grabaciones raw anteriores de este programa."""
        for f in glob.glob(os.path.join(RAM_DIR, PREFIJO_RAW + "*")):
            os.remove(f)