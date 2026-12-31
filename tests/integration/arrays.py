import numpy as np
a = np.asarray([[1, 2, 3], [4, 5, 6]], dtype=np.float32)
b = np.array([2, 3, 4])
print(a.shape, a.ndim, a.size)
print(np.clip(a * b - 3, 0, 16).astype(np.uint8).tolist())
print(float(np.linalg.norm(np.array([3, 4]))), float(a.mean()))
print((np.ones((2, 1), dtype=np.int32) + b).tolist())
print(np.maximum(np.zeros(3), np.array([-2.5, 1.5, 3.5])).tolist())
a[1, 1] = 12
print(float(a[1, 1]))
