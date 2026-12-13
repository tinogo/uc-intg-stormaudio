# Debian bookworm ships glibc 2.36, which keeps the driver build compatible
# with the Remote firmware (glibc 2.38)
FROM debian:bookworm-slim AS base

# Separate stage so Dependabot can bump the uv image tag; Docker Hub provides the
# publication dates Dependabot needs for its cooldown
FROM astral/uv:0.13.10 AS uv

FROM base AS python
COPY --from=uv /uv /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_INSTALL_DIR=/python \
    UV_PYTHON_PREFERENCE=only-managed

# binutils provides strip and objdump, which PyInstaller also requires
RUN apt-get update && \
    apt-get install -y --no-install-recommends binutils && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY .python-version pyproject.toml uv.lock ./

# Drop parts of the standalone Python build that are not needed at runtime
RUN uv python install && \
    cd /python/cpython-*.*.*-*/ && \
    rm -rf include share lib/tcl* lib/tk* lib/itcl* lib/thread* lib/libtcl* lib/libtk* \
        lib/python3.*/site-packages/* lib/python3.*/ensurepip lib/python3.*/idlelib \
        lib/python3.*/tkinter lib/python3.*/turtledemo lib/python3.*/lib-dynload/_tkinter* && \
    strip --strip-unneeded bin/python3.[0-9][0-9] lib/libpython3.*.so* lib/python3.*/lib-dynload/*.so

FROM python AS runtime-deps
RUN uv sync --locked --no-dev --no-install-project

FROM python AS driver-build
ARG INTG_NAME=stormaudio
RUN uv sync --locked --no-install-project
COPY driver.json .
COPY uc_intg_stormaudio ./uc_intg_stormaudio
# --optimize 2 strips asserts and docstrings from the bundled bytecode and
# runs the frozen interpreter with -OO; no runtime code depends on either
RUN DRIVER_ID=$(uv run --no-sync python -c "import json; print(json.load(open('driver.json'))['driver_id'])") && \
    uv run --no-sync pyinstaller --clean --onedir --strip --optimize 2 --distpath /dist \
        --name "intg-$DRIVER_ID" "uc_intg_$INTG_NAME/__main__.py"

# Export the PyInstaller bundle: docker build --target driver --output dist .
FROM scratch AS driver
COPY --from=driver-build /dist /

FROM base AS runtime

COPY --from=runtime-deps /python /python
COPY --from=runtime-deps /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /app

RUN mkdir /config

COPY driver.json .
COPY uc_intg_stormaudio ./uc_intg_stormaudio

# Configuration path
ENV UC_CONFIG_HOME="/config"

CMD ["python3", "-m", "uc_intg_stormaudio"]
