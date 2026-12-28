#!/bin/sh
# Starts FreeMoCap server and UI from repos/freemocap. Closing the FreeMoCap window stops both.
here=$(cd "$(dirname "$0")" && pwd)
target="$here/repos/freemocap/run_freemocap.sh"
if [ ! -f "$target" ]; then
    echo "Missing $target. Run 'poe setup' first." >&2
    if [ -t 0 ]; then
        printf 'Press Enter to close. '
        read -r _
    fi
    exit 1
fi
exec sh "$target" "$@"
