FROM node:22-alpine AS build
WORKDIR /app
COPY package.json .
RUN npm install
COPY . .
RUN npm run build
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
RUN apk add --no-cache apache2-utils
COPY 40-demo-auth.sh /docker-entrypoint.d/40-demo-auth.sh
RUN chmod +x /docker-entrypoint.d/40-demo-auth.sh
