FROM simbench-agent:pilot
ARG CLAUDE_VERSION=2.1.322
USER root
RUN npm install --global @anthropic-ai/claude-code@${CLAUDE_VERSION} && npm cache clean --force
USER node
