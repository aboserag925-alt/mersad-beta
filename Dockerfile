FROM python:3.12-slim
WORKDIR /app
COPY server ./server
EXPOSE 8874
CMD ["python3", "server/relay.py", "--db", "/data/mersad.sqlite3", "--port", "8874", "--bind", "0.0.0.0"]
