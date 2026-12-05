FROM debian:bookworm-slim AS python
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/

ENV UV_PYTHON_INSTALL_DIR=/python \
    UV_PYTHON_BIN_DIR=/python/bin \
    UV_PYTHON_PREFERENCE=only-managed

COPY .python-version .
RUN uv python install --default

FROM debian:bookworm-slim

COPY --from=python /python /python
ENV PATH="/python/bin:$PATH"

WORKDIR /app

COPY server.py .

CMD ["python3", "-u", "server.py"]
