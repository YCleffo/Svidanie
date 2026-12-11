FROM nginx:stable-alpine

COPY infrastructure/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY infrastructure/nginx/local-forwarding.conf /etc/nginx/conf.d/00-local-forwarding.conf
COPY infrastructure/nginx/production.conf /etc/nginx/production.conf
COPY compose.yml compose.production.yml /usr/share/lovrenta/release/
ARG LOVRENTA_REVISION=local
LABEL org.opencontainers.image.source="https://github.com/YCleffo/Svidanie" \
      org.opencontainers.image.revision="${LOVRENTA_REVISION}"
