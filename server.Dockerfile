FROM python:3.15-slim-trixie

WORKDIR /app

COPY server.py .

CMD ["python3", "-u", "server.py"]