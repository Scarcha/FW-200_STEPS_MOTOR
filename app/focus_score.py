import cv2

def laplacian_variance(frame):
    frame = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    laplacian = cv2.Laplacian(frame, cv2.CV_64F)
    return laplacian.var()