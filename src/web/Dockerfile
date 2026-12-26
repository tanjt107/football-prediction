FROM node:22-alpine AS builder
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . ./
RUN npm run build

FROM nginx:1.27-alpine
ENV PORT=8080 \
    API_UPSTREAM=http://127.0.0.1:8000 \
    NGINX_ENVSUBST_FILTER="^(PORT|API_UPSTREAM)$"

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
