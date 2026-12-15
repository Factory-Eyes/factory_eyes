# ============================================================================
# Factory Eyes: Dockerfile template for the frontend (React built with Vite)
# To finalise with F (Mariam Ashraf). Copy to frontend/Dockerfile.
#
# Two stages: Node builds the static site, then a small web server (nginx)
# serves it. The final image contains no Node and no source code.
# CHANGE the image tags to the newest exact versions on Docker Hub
# (pinned versions, like the rest of the stack).
# ============================================================================

# ---- Stage 1: build ----
FROM node:24-alpine AS build
WORKDIR /src
# Dependencies first (cached until package-lock.json changes)
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Vite puts the result in /src/dist   (CHANGE if your build folder differs)
RUN npm run build

# ---- Stage 2: serve ----
# nginx-unprivileged runs as a normal user and listens on 8080
FROM nginxinc/nginx-unprivileged:1.28-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=5 \
  CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1
