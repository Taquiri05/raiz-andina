FROM node:24-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . ./

ARG VITE_API_URL
ARG VITE_MP_PUBLIC_KEY
ENV VITE_API_URL=${VITE_API_URL} \
    VITE_MP_PUBLIC_KEY=${VITE_MP_PUBLIC_KEY}

RUN npm run build

FROM nginx:1.30.8-alpine-slim@sha256:e9eaa7298465eab06d618c51556fdcf3fb5061f9ff40bd28ee898fbd7ee7f900

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=6 \
  CMD wget --spider --quiet http://127.0.0.1/ || exit 1
