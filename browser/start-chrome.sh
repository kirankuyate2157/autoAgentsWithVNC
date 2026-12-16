#!/bin/sh
# Remove stale locks left by an unclean shutdown so supervisor can always restart Chrome.
rm -f /data/chrome/SingletonLock /data/chrome/SingletonCookie /data/chrome/SingletonSocket
sleep 3
exec chromium \
  --user-data-dir=/data/chrome \
  --remote-debugging-port=9222 --remote-debugging-address=127.0.0.1 \
  --no-sandbox --disable-dev-shm-usage --disable-gpu \
  --no-first-run --no-default-browser-check --password-store=basic \
  --window-position=0,0 --window-size=1440,900 --lang=en-US \
  --disable-features=Translate,MediaRouter \
  --download-default-directory=/downloads \
  about:blank
