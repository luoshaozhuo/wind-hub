"""Serve the built SPA and the real Web Server on a private HTTPS origin."""

import os
import secrets
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from web_server.main import create_app


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        key = folder / "tls.key"
        cert = folder / "tls.crt"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            check=True,
            stderr=subprocess.DEVNULL,
        )
        secret = folder / "identity"
        secret.write_text(secrets.token_hex(32))
        os.environ["WINDHUB_INITIAL_PASSWORD"] = os.environ.pop("WH_E2E_PASSWORD")
        config = {
            f"{name}_dir": str(folder / name)
            for name in ("audit", "work", "business", "backup", "staging", "artifact")
        }
        config.update(
            origin="https://127.0.0.1:15175",
            identity_secret_ref=str(secret),
            original_path=str(root / "deploy/windhub_configuration.sqlite3"),
            static_dir=str(root / "src/web_admin/dist"),
        )
        uvicorn.run(
            create_app(config),
            host="127.0.0.1",
            port=15175,
            ssl_keyfile=str(key),
            ssl_certfile=str(cert),
            access_log=False,
        )


if __name__ == "__main__":
    main()
