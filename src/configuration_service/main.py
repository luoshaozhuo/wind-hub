"""Process entrypoint for the current SQLite runtime configuration contract."""

from configuration_service.current_main import main


if __name__ == "__main__":
    raise SystemExit(main())
