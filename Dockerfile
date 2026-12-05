FROM debian:trixie-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_INSTALL_DIR=/python \
    UV_PYTHON_PREFERENCE=only-managed

WORKDIR /app

COPY .python-version pyproject.toml uv.lock ./
RUN uv python install && \
    uv sync --locked --no-dev --no-install-project

# Drop parts of the standalone Python build that are not needed at runtime
RUN apt-get update && \
    apt-get install -y --no-install-recommends binutils && \
    cd /python/cpython-*.*.*-*/ && \
    rm -rf include share lib/tcl* lib/tk* lib/itcl* lib/thread* lib/libtcl* lib/libtk* \
        lib/python3.*/site-packages/* lib/python3.*/ensurepip lib/python3.*/idlelib \
        lib/python3.*/tkinter lib/python3.*/turtledemo lib/python3.*/lib-dynload/_tkinter* && \
    strip --strip-unneeded bin/python3.[0-9][0-9] lib/libpython3.*.so* lib/python3.*/lib-dynload/*.so

FROM debian:trixie-slim

COPY --from=builder /python /python
COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /app

RUN mkdir /config

COPY driver.json .
COPY uc_intg_stormaudio ./uc_intg_stormaudio

# Configuration path
ENV UC_CONFIG_HOME="/config"

CMD ["python3", "-m", "uc_intg_stormaudio"]
