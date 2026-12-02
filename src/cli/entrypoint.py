"""Unified image entrypoint. Select one role; never infer a business role from YAML."""

from __future__ import annotations

import sys
from collections.abc import Callable


_ROLES: dict[str, str] = {
    "configuration": "configuration_service.current_main",
    "collector": "collector.current_main",
    "sink": "sink_service.current_main",
    "storage": "storage_service.current_main",
    "commander": "commander.current_main",
    "gateway": "industrial_gateway.current_main",
    "data-generator": "data_generator.current_main",
}


def main() -> int:
    arguments = sys.argv[1:]
    if not arguments or arguments[0] == "cli":
        from cli.main import main as run_cli

        sys.argv = ["windhub", *arguments[1:]] if arguments else ["windhub", "--help"]
        run_cli()
        return 0
    if len(arguments) < 2 or arguments[0] != "serve":
        raise SystemExit("usage: windhub serve ROLE [--config BOOTSTRAP] | cli COMMAND")
    role = arguments[1]
    target = _ROLES.get(role)
    if target is None:
        raise SystemExit(f"unknown role: {role}")
    if role == "configuration":
        if arguments[2:4] != ["--config", "/opt/wind-hub/deploy/configuration.yaml"] or len(arguments) != 4:
            raise SystemExit("Configuration role requires explicit --config /opt/wind-hub/deploy/configuration.yaml")
        from configuration_service.current_main import main as run_configuration

        return run_configuration(arguments[2:])
    if len(arguments) != 2:
        raise SystemExit("business role accepts only SERVICE_ID and CONFIGURATION_ENDPOINT environment")
    if role == "collector":
        from collector.current_main import main as run
    elif role == "commander":
        from commander.current_main import main as run
    elif role == "gateway":
        from industrial_gateway.current_main import main as run
    elif role == "data-generator":
        from data_generator.current_main import main as run
    elif role == "sink":
        from sink_service.current_main import main as run
    else:
        from storage_service.current_main import main as run
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
