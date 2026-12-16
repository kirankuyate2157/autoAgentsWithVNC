# OpenClaw requires Node >=24.16.0 <25 || >=26.1.0, so 22.x fails at npm install.
FROM node:24-bookworm-slim
ARG OPENCLAW_VERSION=latest
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates curl \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g "openclaw@${OPENCLAW_VERSION}" \
 && mkdir -p /home/node/.openclaw && chown -R node:node /home/node
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
USER node
ENV HOME=/home/node
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
