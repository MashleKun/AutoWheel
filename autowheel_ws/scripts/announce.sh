#!/bin/bash
# Host only. Avahi publishes an additional name while this command is running.
set -eu
addr=$(ip -4 -o addr show dev "${1:-wlan0}" scope global | awk 'NR==1 {split($4,a,"/");print a[1]}')
[[ -n $addr ]] || { echo 'No LAN address on that interface'; exit 1; }
echo "http://$addr:8080"
if command -v avahi-publish-address >/dev/null; then
    exec avahi-publish-address -R wheelchair.local "$addr"
elif python3 -I -c 'import dbus' 2>/dev/null; then
    exec python3 -I "$(dirname "$0")/announce.py" "${1:-wlan0}" "$addr"
else
    echo "avahi-publish-address missing, use the IP above or $(hostname).local"
fi
