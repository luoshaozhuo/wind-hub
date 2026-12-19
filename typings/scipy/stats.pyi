from numpy.typing import ArrayLike

class PearsonRResult:
    statistic: float

def pearsonr(x: ArrayLike, y: ArrayLike) -> PearsonRResult: ...
