"""Process entrypoint for the current SQLite runtime configuration contract."""

from collector.current_main import main


if __name__ == "__main__":
    raise SystemExit(main())
