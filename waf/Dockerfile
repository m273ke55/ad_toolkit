FROM nginx:1.27-alpine

RUN apk add --no-cache tcpdump bash && mkdir -p /etc/nginx/waf

COPY nginx.conf /etc/nginx/nginx.conf
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
