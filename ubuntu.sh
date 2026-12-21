#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PATH="$PWD/.tools/bin:$PATH"
if [ "${1:-}" != setup ]; then
    exec python3 studio.py "$@"
fi

. /etc/os-release
if [ "$ID" != ubuntu ] || [ "$VERSION_ID" != 24.04 ]; then
    echo "Expected Ubuntu 24.04, got $PRETTY_NAME" >&2
    exit 1
fi
if ! command -v nvidia-smi >/dev/null || ! nvidia-smi -L | grep -q 'GPU '; then
    echo "Check GPU assignment and NVIDIA runtime (compute,utility) on the rental host." >&2
    exit 1
fi
nvidia-smi --query-gpu=name,driver_version,memory.free --format=csv
df -h . /tmp
# Reuse a complete environment from an earlier run on this rental.
if [ ! -e ACE-Step-1.5 ]; then
    for prev in ../a10-*/; do
        if [ -s "${prev}results/packages.txt" ] && [ -x "${prev}ACE-Step-1.5/.venv/bin/python" ] && [ -x "${prev}.tools/bin/uv" ]; then
            ln -s "$(realpath "${prev}ACE-Step-1.5")" ACE-Step-1.5
            if [ ! -e .tools ]; then ln -s "$(realpath "${prev}.tools")" .tools; fi
            echo "Reusing ACE-Step environment"
            exit 0
        fi
    done
fi
as_root() {
    if [ "$(id -u)" = 0 ]; then
        "$@"
    elif command -v sudo >/dev/null; then
        sudo "$@"
    else
        echo "Installing system packages requires root or sudo." >&2
        exit 1
    fi
}
as_root apt-get update
as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ca-certificates git python3 python3-venv ffmpeg libsndfile1 libgomp1 build-essential
if ! command -v uv >/dev/null; then
    python3 -m venv .tools
    .tools/bin/python -m pip install uv
fi
uv --version
uv python install 3.11
exec python3 studio.py setup
