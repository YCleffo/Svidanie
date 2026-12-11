# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS node-tools

FROM python:3.13-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY apps/backend/requirements.txt apps/backend/requirements.lock.txt ./
RUN --mount=type=cache,target=/root/.cache/pip --mount=type=bind,source=wheelhouse,target=/wheelhouse pip install --find-links=/wheelhouse --only-binary=imageio-ffmpeg -r requirements.txt && pip check
RUN ln -s "$(python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')" /usr/local/bin/ffmpeg && ffmpeg -version
RUN useradd --create-home --uid 10001 app && install -d -o app -g app -m 0700 /var/lib/platform-media
COPY --chown=app:app apps/backend/app ./app
COPY --chown=app:app apps/bot ./bot
COPY --chown=app:app apps/backend/alembic.ini ./alembic.ini
COPY --chown=app:app apps/backend/migrations ./migrations
ARG LOVRENTA_REVISION=local
LABEL org.opencontainers.image.source="https://github.com/YCleffo/Svidanie" \
      org.opencontainers.image.revision="${LOVRENTA_REVISION}"
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS quality
USER root
COPY --from=node-tools /usr/local/bin/node /usr/local/bin/node
COPY --from=node-tools /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && node --version
ENV PYRIGHT_PYTHON_GLOBAL_NODE=1
COPY apps/backend/requirements-dev.txt ./requirements-dev.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements-dev.txt && pip check
RUN npm install --global pyright@1.1.414 && pyright --version
USER app
WORKDIR /workspace
CMD ["bash"]
