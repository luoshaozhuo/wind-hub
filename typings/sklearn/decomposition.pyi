import numpy as np
from numpy.typing import ArrayLike, NDArray

class PCA:
    explained_variance_ratio_: NDArray[np.float64]
    def __init__(self, *, n_components: int) -> None: ...
    def fit_transform(self, x: ArrayLike, /) -> NDArray[np.float64]: ...
