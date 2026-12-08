FROM nginx:1.27-alpine

RUN apk add --no-cache tcpdump bash && \
    mkdir -p /etc/nginx/waf && \
    touch /etc/nginx/waf/common.conf /etc/nginx/waf/news.conf /etc/nginx/waf/web.conf /etc/nginx/waf/smp.conf /etc/nginx/waf/blackline.conf

COPY nginx.conf.template /etc/nginx/nginx.conf.template
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 3000 5000 5001 7000 8080 8081
ENTRYPOINT ["/entrypoint.sh"]
