import numpy as np
from numpy.typing import ArrayLike, NDArray

def confusion_matrix(
    y_true: ArrayLike, y_pred: ArrayLike, *, labels: ArrayLike
) -> NDArray[np.int64]: ...
