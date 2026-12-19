import numpy as np
from numpy.typing import ArrayLike, NDArray

_Array = NDArray[np.float64]

def welch(
    x: ArrayLike, *, fs: float, window: str, nperseg: int, noverlap: int, detrend: str
) -> tuple[_Array, _Array]: ...
def spectrogram(
    x: ArrayLike, *, fs: float, window: str, nperseg: int, noverlap: int, detrend: str
) -> tuple[_Array, _Array, _Array]: ...
