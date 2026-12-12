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
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m -u 10001 tinycorp && mkdir /data && chown tinycorp /data
COPY backend backend
COPY --from=ui /src/dist dist
ENV DATABASE_URL=sqlite:////data/tinycorp.db
USER tinycorp
EXPOSE 8000
CMD ["python","-m","uvicorn","backend.public:app","--host","0.0.0.0","--port","8000"]
