#!/bin/sh
sleep 2
mkdir -p /tmp/vnc && x11vnc -storepasswd "${VNC_PASSWORD:?VNC_PASSWORD missing}" /tmp/vnc/pass >/dev/null 2>&1
exec x11vnc -display :99 -forever -shared -rfbport 5900 -localhost -rfbauth /tmp/vnc/pass -noxdamage -quiet
