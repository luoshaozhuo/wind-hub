from collections.abc import Iterable, Mapping
from contextlib import AbstractContextManager
from io import BytesIO

class Worksheet:
    def write_row(self, row: int, col: int, data: Iterable[object]) -> int: ...

class Workbook(AbstractContextManager["Workbook"]):
    def __init__(self, filename: BytesIO, options: Mapping[str, bool]) -> None: ...
    def add_worksheet(self, name: str) -> Worksheet: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object,
    ) -> None: ...
