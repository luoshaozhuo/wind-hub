import numpy as np
from numpy.typing import ArrayLike, NDArray

class StandardScaler:
    def fit_transform(self, x: ArrayLike, /) -> NDArray[np.float64]: ...
