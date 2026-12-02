"""Storage production entrypoint without YAML, Bundle or Snapshot fallback."""

from storage_service.current_main import main


if __name__ == "__main__":
    raise SystemExit(main())
