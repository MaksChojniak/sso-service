FROM node:22-alpine AS base
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .

# ---- dev ----
FROM base AS dev
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

# ---- build ----
FROM base AS build
RUN npm run build

# ---- prod ----
# No web server: the external nginx serves the files. On deploy this image runs once and
# copies the build into the host directory that nginx serves (see docker-compose.prod.yml).
FROM busybox:stable AS prod
COPY --from=build /app/dist /dist
CMD ["sh", "-c", "mkdir -p /out && cp -a /dist/. /out/"]
