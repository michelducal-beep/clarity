#!/bin/sh
set -eu
cd "$(dirname "$0")"
for interpreter in python3 python; do
    if command -v "$interpreter" >/dev/null 2>&1 && "$interpreter" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
        exec "$interpreter" setup_demo.py doctor
    fi
done
echo 'Wymagany Python 3.10+ (zalecany 3.12). Sprawdź PATH.' >&2
exit 1
