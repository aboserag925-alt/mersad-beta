FROM python:3.12-slim
WORKDIR /app
COPY server ./server
RUN groupadd --system --gid 10001 mersad \
 && useradd --system --uid 10001 --gid mersad --no-create-home --shell /usr/sbin/nologin mersad \
 && mkdir -p /data && chown mersad:mersad /data
USER mersad
EXPOSE 8874
CMD ["python3", "server/relay.py", "--db", "/data/mersad.sqlite3", "--port", "8874", "--bind", "0.0.0.0"]
