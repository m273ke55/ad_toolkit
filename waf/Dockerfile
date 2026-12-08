FROM owasp/modsecurity-crs:nginx-alpine

USER root

RUN apk add --no-cache tcpdump iproute2 gettext bash

COPY move_pcap.sh /usr/local/bin/move_pcap.sh
COPY entrypoint.sh /usr/local/bin/waf-entrypoint.sh
COPY modsec/main.conf /etc/nginx/modsec/main.conf
COPY nginx.arena.conf.template /etc/nginx/nginx.arena.conf.template
COPY nginx.custom.conf.template /etc/nginx/nginx.custom.conf.template

RUN chmod +x /usr/local/bin/move_pcap.sh /usr/local/bin/waf-entrypoint.sh \
    && mkdir -p /etc/nginx/waf/rules /pcaps/.tmp /var/log/nginx

ENTRYPOINT ["/usr/local/bin/waf-entrypoint.sh"]
