"""Publish a temporary Avahi A record on one interface. No hostname changes."""

import signal, socket, sys
import dbus

name, addr = sys.argv[1:3]
iface = socket.if_nametoindex(name)
bus = dbus.SystemBus()
service = "org.freedesktop.Avahi"
server = dbus.Interface(bus.get_object(service, "/"), service + ".Server")
group = dbus.Interface(bus.get_object(service, server.EntryGroupNew()), service + ".EntryGroup")
try:
    group.AddAddress(iface, 0, 16, "wheelchair.local", addr)  # IPv4, AVAHI_PUBLISH_NO_REVERSE
    group.Commit()
    import time

    for _ in range(50):
        state = group.GetState()
        if state == 2:
            break
        if state in (3, 4):
            raise SystemExit("mDNS conflict. Use the IP shown above.")
        time.sleep(0.1)
    else:
        raise SystemExit("mDNS unavailable. Use the IP shown above.")
    print("http://wheelchair.local:8080  |  Ctrl+C to withdraw")
    while group.GetState() == 2:
        time.sleep(2)
except KeyboardInterrupt:
    pass
finally:
    group.Free()
