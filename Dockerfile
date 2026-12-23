# The React UI, the Node server and the Python agent in one image.
# Build:  docker build -t remote-job-agent .
# Run:    docker run --rm -p 127.0.0.1:4300:4300 -v "$PWD/results:/app/results" remote-job-agent
FROM node:22-bookworm-slim AS web
WORKDIR /app
COPY package.json package-lock.json tsconfig.base.json ./
COPY packages/shared-types/package.json packages/shared-types/
COPY services/bff/package.json services/bff/
COPY frontend-react/package.json frontend-react/
COPY desktop/package.json desktop/
RUN npm ci
COPY packages packages
COPY services services
COPY frontend-react frontend-react
RUN npm run build -w @rja/shared-types -w @rja/bff -w @rja/web && npm prune --omit=dev

FROM python:3.11-slim-bookworm
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=web /usr/local/bin/node /usr/local/bin/node
COPY . .
COPY --from=web /app/node_modules node_modules
COPY --from=web /app/packages/shared-types/dist packages/shared-types/dist
COPY --from=web /app/services/bff/dist services/bff/dist
COPY --from=web /app/frontend-react/dist frontend-react/dist
# Live GitHub audit and research runs rewrite these files, also under `docker run --user`.
RUN useradd --create-home app && mkdir -p results && chown -R app:app /app \
    && chmod -R a+rwX github_audit.md github_readme_patches research
USER app
# Listens inside the container only. Publish the port on the host's 127.0.0.1.
ENV BFF_HOST=0.0.0.0 RJA_PYTHON=python RJA_DATA_DIR=/app/results PYTHONUNBUFFERED=1
EXPOSE 4300
HEALTHCHECK --interval=30s --timeout=5s CMD ["node", "-e", "fetch('http://127.0.0.1:4300/health').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"]
CMD ["node", "services/bff/dist/server.js"]
