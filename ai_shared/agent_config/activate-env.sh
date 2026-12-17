#!/usr/bin/env bash
# Codex 通过 BASH_ENV source；Claude SessionStart 执行并登记到 CLAUDE_ENV_FILE。
_wind_hub_activate() {
    local root conda_init interpreter
    for root in "$HOME/miniconda312" "$HOME/miniconda3"; do
        conda_init="$root/etc/profile.d/conda.sh"
        interpreter="$root/envs/wind-hub/bin/python"
        [[ -f "$conda_init" && -x "$interpreter" ]] || continue
        "$interpreter" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' || continue
        source "$conda_init" && conda activate "$root/envs/wind-hub" || return 1
        return 0
    done
    printf 'wind-hub: Python 3.12.x Conda environment not found\n' >&2
    return 1
}

if ! _wind_hub_activate; then
    printf 'wind-hub: failed to activate Conda environment\n' >&2
    exit 1
fi
unset -f _wind_hub_activate

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    if [[ -z "${CLAUDE_ENV_FILE:-}" ]]; then
        printf 'wind-hub: SessionStart requires CLAUDE_ENV_FILE\n' >&2
        exit 1
    fi
    printf 'source %q\n' "$(realpath "${BASH_SOURCE[0]}")" >> "$CLAUDE_ENV_FILE"
fi
