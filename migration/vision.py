"""Signatures for the native image kernels. Values follow OpenCV's Python API."""

CALLS = {
    "cv2.resize": "23456", "cv2.cvtColor": "2", "cv2.GaussianBlur": "3456",
    "cv2.blur": "2", "cv2.Sobel": "4", "cv2.Laplacian": "2",
    "cv2.dilate": "2", "cv2.erode": "2", "cv2.getStructuringElement": "2",
    "cv2.morphologyEx": "3", "cv2.absdiff": "2", "cv2.add": "2",
    "cv2.subtract": "2", "cv2.multiply": "2", "cv2.min": "2", "cv2.max": "2",
    "cv2.addWeighted": "5", "cv2.threshold": "4", "cv2.flip": "2",
    "numpy.histogram": "3",
}

CONSTANTS = {"cv2."+k:v for k,v in {
    "INTER_NEAREST":0, "INTER_LINEAR":1, "INTER_CUBIC":2, "INTER_AREA":3,
    "COLOR_RGB2BGR":4, "COLOR_BGR2RGB":4, "COLOR_BGR2GRAY":6, "COLOR_RGB2GRAY":7,
    "COLOR_GRAY2RGB":8, "COLOR_GRAY2BGR":8, "COLOR_BGRA2GRAY":10, "COLOR_RGBA2GRAY":11,
    "COLOR_BGRA2BGR":1, "COLOR_RGBA2RGB":1, "COLOR_BGRA2RGB":3, "COLOR_RGBA2BGR":3,
    "CV_32F":5, "CV_64F":6, "CV_8U":0, "BORDER_DEFAULT":4, "BORDER_REFLECT_101":4,
    "BORDER_REFLECT":2, "BORDER_REPLICATE":1, "MORPH_RECT":0, "MORPH_ELLIPSE":2,
    "MORPH_ERODE":0, "MORPH_DILATE":1, "MORPH_OPEN":2, "MORPH_CLOSE":3,
    "MORPH_GRADIENT":4, "MORPH_TOPHAT":5, "MORPH_BLACKHAT":6, "THRESH_BINARY":0,
    "THRESH_BINARY_INV":1,
}.items()}
