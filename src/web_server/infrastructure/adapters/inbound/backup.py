"""配置备份响应。"""

from fastapi import Response

from web_server.infrastructure.persistence.store import digest
from web_server.infrastructure.persistence.workspace import Workspace


def download(project: Workspace, status: int = 200) -> Response:
    data = project.path.read_bytes()
    return Response(
        data,
        status_code=status,
        media_type="application/vnd.sqlite3",
        headers={"ETag": '"' + digest(data) + '"'},
    )
