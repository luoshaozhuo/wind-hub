"""Unified image entrypoint. Select one role; never infer a business role from YAML."""

from __future__ import annotations

import sys

_ROLES: dict[str, str] = {
    "web-server": "web_server.main",
    "configuration": "configuration_service.main",
    "collector": "collector.main",
    "sink": "sink_service.main",
    "storage": "storage_service.main",
    "commander": "commander.main",
    "gateway": "industrial_gateway.main",
    "data-generator": "data_generator.main",
    "energy-evaluator": "energy_evaluator.main",
    "energy-manager": "energy_manager.main",
}


def main() -> int:
    arguments = sys.argv[1:]
    if not arguments or arguments[0] == "cli":
        from cli.main import main as run_cli

        sys.argv = ["windhub", *arguments[1:]]
        run_cli()
        return 0
    if len(arguments) < 2 or arguments[0] != "serve":
        raise SystemExit("usage: windhub serve ROLE [--config BOOTSTRAP] | cli COMMAND")
    role = arguments[1]
    target = _ROLES.get(role)
    if target is None:
        raise SystemExit(f"unknown role: {role}")
    if role == "web-server":
        from web_server.main import main as run_web

        sys.argv = ["wind-hub-web", *arguments[2:]]
        run_web()
        return 0
    if role == "configuration":
        if (
            arguments[2:4] != ["--config", "/opt/wind-hub/deploy/configuration.yaml"]
            or len(arguments) != 4
        ):
            raise SystemExit(
                "Configuration role requires explicit --config "
                "/opt/wind-hub/deploy/configuration.yaml"
            )
        from configuration_service.main import main as run_configuration

        return run_configuration(arguments[2:])
    if len(arguments) != 2:
        raise SystemExit(
            "business role accepts only SERVICE_ID and CONFIGURATION_ENDPOINT environment"
        )
    # Business process entrypoints must not receive the image dispatch argv.
    sys.argv = [f"windhub-{role}"]
    if role == "collector":
        from collector.main import main as run_collector

        return run_collector()
    if role == "commander":
        from commander.main import main as run_commander

        return run_commander()
    if role == "gateway":
        from industrial_gateway.main import main as run_gateway

        return run_gateway()
    if role == "data-generator":
        from data_generator.main import main as run_generator

        return run_generator()
    if role == "sink":
        from sink_service.main import main as run_sink

        return run_sink()
    if role == "energy-evaluator":
        from energy_evaluator.main import main as run_evaluator

        return run_evaluator()
    if role == "energy-manager":
        from energy_manager.main import main as run_energy

        return run_energy()
    from storage_service.main import main as run_storage

    return run_storage()


if __name__ == "__main__":
    raise SystemExit(main())
