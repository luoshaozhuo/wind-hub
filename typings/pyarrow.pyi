from collections.abc import Mapping
from contextlib import AbstractContextManager
from types import TracebackType
from typing import Any, BinaryIO

class Schema:
    metadata: dict[bytes, bytes] | None

class Table:
    schema: Schema
    @classmethod
    def from_pylist(cls, mapping: list[dict[str, Any]]) -> Table: ...
    def replace_schema_metadata(self, metadata: Mapping[bytes, bytes]) -> Table: ...
    def to_pylist(self) -> list[dict[str, Any]]: ...

class Buffer:
    def to_pybytes(self) -> bytes: ...

class BufferOutputStream:
    def getvalue(self) -> Buffer: ...

class RecordBatchWriter(AbstractContextManager["RecordBatchWriter"]):
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
        /,
    ) -> None: ...
    def write_table(self, table: Table) -> None: ...

class RecordBatchStreamReader:
    def read_all(self) -> Table: ...

class _IPC:
    def new_stream(self, sink: BufferOutputStream, schema: Schema) -> RecordBatchWriter: ...
    def new_file(self, sink: BufferOutputStream, schema: Schema) -> RecordBatchWriter: ...
    def open_stream(self, source: BinaryIO) -> RecordBatchStreamReader: ...

ipc: _IPC
