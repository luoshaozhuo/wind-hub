"""Sink production entrypoint from authoritative Configuration SQLite."""

from sink_service.current_main import main


if __name__ == "__main__":
    raise SystemExit(main())
