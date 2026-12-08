#!/bin/bash
set -e

export MODSEC_ENABLED="${MODSEC_ENABLED:-on}"
export WAF_LISTEN_PORT="${WAF_LISTEN_PORT:-8080}"
export WAF_UPSTREAM="${WAF_UPSTREAM:-127.0.0.1:18080}"

mkdir -p /etc/nginx/waf/rules
if ! ls /etc/nginx/waf/rules/*.conf >/dev/null 2>&1; then
    echo "# empty" > /etc/nginx/waf/rules/00-empty.conf
fi

if [ -f /etc/nginx/waf/nginx.custom.conf ]; then
    cp /etc/nginx/waf/nginx.custom.conf /etc/nginx/nginx.conf
elif [ "${WAF_MODE:-custom}" = "arena" ]; then
    envsubst '${MODSEC_ENABLED} ${NEWS_HOST} ${WEB_FRONT_HOST} ${WEB_BACK_HOST} ${SMP_HOST} ${BL_APP_HOST} ${BL_WEB_HOST}' \
        < /etc/nginx/nginx.arena.conf.template > /etc/nginx/nginx.conf
else
    envsubst '${MODSEC_ENABLED} ${WAF_LISTEN_PORT} ${WAF_UPSTREAM}' \
        < /etc/nginx/nginx.custom.conf.template > /etc/nginx/nginx.conf
fi

if [ "${ENABLE_PCAP:-0}" = "1" ]; then
    mkdir -p /pcaps/.tmp
    IFACE="${PCAP_IFACE:-}"
    if [ -z "$IFACE" ]; then
        IFACE=$(ip -4 -o addr show | awk '/10\.60\./ {print $2; exit}')
        IFACE=${IFACE:-any}
    fi
    ROTATE="${PCAP_ROTATE_SEC:-30}"
    FILTER="${PCAP_FILTER:-port 3000 or port 5000 or port 5001 or port 7000 or port 8080 or port 8081}"
    tcpdump -i "$IFACE" -U -G "$ROTATE" \
        -w "/pcaps/.tmp/cap-%Y-%m-%d_%H.%M.%S.pcap" \
        -z /usr/local/bin/move_pcap.sh \
        $FILTER >/dev/null 2>&1 &
fi

exec nginx -g "daemon off;"
