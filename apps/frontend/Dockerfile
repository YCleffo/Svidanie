# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --ignore-scripts --no-audit --no-fund
COPY . .
RUN npm run postinstall

FROM dependencies AS quality
RUN npm audit --audit-level=moderate && npm run lint -- --max-warnings=0 && npm run typecheck && npm test && npm run build

FROM dependencies AS build
RUN npm run build

FROM node:24-bookworm-slim AS runtime
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3000
WORKDIR /app
COPY --from=build --chown=node:node /app/.output ./.output
ARG LOVRENTA_REVISION=local
LABEL org.opencontainers.image.source="https://github.com/YCleffo/Svidanie" \
      org.opencontainers.image.revision="${LOVRENTA_REVISION}"
USER node
EXPOSE 3000
CMD ["node", ".output/server/index.mjs"]
