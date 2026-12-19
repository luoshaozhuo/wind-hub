"""Generate Web client contracts offline, or compare both files without writing the checkout."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

UI = Path(__file__).resolve().parents[1] / "src/web_admin"
GENERATED = UI / "src/api/generated"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(UI.parent))
    from web_server.main import create_app

    schema = create_app({}).openapi()
    if not schema["paths"]:
        raise ValueError("Empty Web Server contract")
    with TemporaryDirectory() as directory:
        source = Path(directory) / "openapi.json"
        types = Path(directory) / "schema.d.ts"
        source.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        subprocess.run(
            [UI / "node_modules/.bin/openapi-typescript", source, "-o", types], cwd=UI, check=True
        )
        if args.check:
            changed = []
            for file in (source, types):
                target = GENERATED / file.name
                if not target.exists() or target.read_bytes() != file.read_bytes():
                    changed.append(file.name)
            if changed:
                print("Contract drift:", ", ".join(changed))
                return 1
        else:
            GENERATED.mkdir(parents=True, exist_ok=True)
            for file in (source, types):
                (GENERATED / file.name).write_bytes(file.read_bytes())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
