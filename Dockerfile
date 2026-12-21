FROM node:24-bookworm-slim AS ui
WORKDIR /src
COPY package*.json ./
RUN npm ci
COPY index.html tsconfig.json vite.config.js ./
COPY public public
COPY src src
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ARG INSTALL_LUXOR=1
RUN if [ "$INSTALL_LUXOR" = "1" ]; then apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && curl -fsSL https://luxor.ai/install.sh -o /tmp/luxor-install.sh && sh /tmp/luxor-install.sh && install -m 0755 /root/.local/bin/luxor /usr/local/bin/luxor && luxor --version && rm -f /tmp/luxor-install.sh && rm -rf /var/lib/apt/lists/*; fi
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m -u 10001 tinycorp && mkdir /data && chown tinycorp /data
COPY backend backend
COPY --from=ui /src/dist dist
ENV DATABASE_URL=sqlite:////data/tinycorp.db
USER tinycorp
EXPOSE 8000
CMD ["python","-m","backend.serve"]
