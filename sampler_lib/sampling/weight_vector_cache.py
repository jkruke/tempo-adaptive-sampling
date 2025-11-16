import numpy as np


class WeightVectorCache:
    def __init__(self):
        self._weights = {}

    def get_weights(self, length: int) -> np.ndarray[float]:
        if length in self._weights:
            return self._weights[length]

        weights = np.arange(start=length, stop=0, step=-1, dtype=np.float64)  # [L, L-1, L-2, ..., 1.0]
        weights = weights ** 4  # w^4
        weights /= np.sum(weights)  # normalize weights
        self._weights[length] = weights
        return weights
