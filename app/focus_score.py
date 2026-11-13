import cv2
import numpy as np

def laplacian_variance(frame: np.ndarray) -> float:
    if len(frame.shape) == 3:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    else:
        gray = frame

    h, w = gray.shape
    dh, dw = int(h * 0.2), int(w * 0.2)
    roi = gray[dh:h-dh, dw:w-dw]

    blurred = cv2.GaussianBlur(roi, (3, 3), 0)

    return float(cv2.Laplacian(blurred, cv2.CV_64F).var())