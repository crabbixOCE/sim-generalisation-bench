FROM node:22.21.1-bookworm-slim
ARG CODEX_VERSION=0.169.1
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-venv ca-certificates procps iproute2 \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/analysis \
    && /opt/analysis/bin/pip install --no-cache-dir numpy==2.3.4 \
    && npm install --global @openai/codex@${CODEX_VERSION} \
    && npm cache clean --force \
    && mkdir -p /app/work /logs/agent /logs/artifacts /installed-agent \
    && chown -R node:node /app /logs /installed-agent
ENV PATH="/opt/analysis/bin:${PATH}"
COPY network.py /opt/simbench/network.py
COPY probe.py /usr/local/bin/probe
RUN chmod 755 /usr/local/bin/probe
WORKDIR /app
USER node

