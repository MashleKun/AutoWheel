#!/bin/bash
# Run on the Pi host only after matching the C1 adapter. No catch-all USB ID rule.
set -euo pipefail
[[ ${1:-} =~ ^/dev/tty(USB|ACM)[0-9]+$ && -c $1 ]] || { echo "Specify an identified C1 serial port"; exit 2; }
props=$(udevadm info -q property -n "$1")
field() { sed -n "s/^$1=//p" <<<"$props" | head -n1; }
vid=$(field ID_VENDOR_ID)
pid=$(field ID_MODEL_ID)
serial=$(field ID_SERIAL_SHORT)
[[ $vid =~ ^[0-9a-fA-F]{4}$ && $pid =~ ^[0-9a-fA-F]{4}$ && $serial =~ ^[A-Za-z0-9._-]+$ ]] ||
    { echo "Adapter needs a stable unique serial. Use /dev/serial/by-path instead."; exit 3; }
rule=$(printf 'SUBSYSTEM=="tty", ENV{ID_VENDOR_ID}=="%s", ENV{ID_MODEL_ID}=="%s", ENV{ID_SERIAL_SHORT}=="%s", SYMLINK+="aw-c1"' "$vid" "$pid" "$serial")
echo "$rule"
if [[ ${2:-} == --install ]]; then
    [[ $EUID == 0 ]] || { echo "Run the install step as root"; exit 4; }
    set -o noclobber
    echo "$rule" >/etc/udev/rules.d/99-autowheel-c1.rules
    udevadm control --reload-rules
    echo 'Reconnect the C1 while the bench is idle.'
fi
