FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive DISPLAY=:99 LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
      chromium xvfb x11vnc novnc websockify supervisor openbox \
      fonts-liberation fonts-noto-color-emoji fonts-noto-cjk \
      curl ca-certificates procps tini dbus-x11 \
 && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 agent \
 && mkdir -p /data/chrome /downloads /resume \
 && chown -R agent:agent /data /downloads
COPY supervisord.conf /etc/supervisord.conf
COPY start-chrome.sh start-vnc.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/start-chrome.sh /usr/local/bin/start-vnc.sh
USER agent
EXPOSE 6080 9222
ENTRYPOINT ["/usr/bin/tini","--"]
CMD ["supervisord","-n","-c","/etc/supervisord.conf"]
