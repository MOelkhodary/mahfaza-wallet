FROM nginx:1.27-alpine

ENV API_URL=http://api:8000 \
    DNS_RESOLVER=127.0.0.11

COPY default.conf.template /etc/nginx/templates/
COPY index.html /usr/share/nginx/html/

EXPOSE 80
