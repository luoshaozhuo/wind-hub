"""Commander service production entrypoint driven by current Configuration."""

from commander.current_main import main


if __name__ == "__main__":
    raise SystemExit(main())
