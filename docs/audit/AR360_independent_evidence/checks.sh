set -eu
changed=$(git diff --name-only 5855c3721 HEAD -- src tests)
run targeted python -m pytest -q $(git diff --name-only 5855c3721 HEAD -- tests) tests/sink_service/redis/test_redis_ttl.py --junitxml=$R/targeted.xml &
run lint ruff check $changed &
run format ruff format --check $changed &
run types mypy --strict $(git diff --name-only 5855c3721 HEAD -- src) &
wait
