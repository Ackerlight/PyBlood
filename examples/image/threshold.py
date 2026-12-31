"""Find bright pixels in a tiny RGB image. No external image file needed."""
import numpy as np
import cv2

pixels = np.array([[[240, 240, 240], [25, 25, 25], [255, 0, 0]],
                   [[0, 255, 0], [0, 0, 255], [170, 170, 170]]], dtype=np.uint8)
gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
level, mask = cv2.threshold(gray, 128, 255, cv2.THRESH_BINARY)
print("Brightness", gray.tolist())
print("Mask", mask.tolist())
